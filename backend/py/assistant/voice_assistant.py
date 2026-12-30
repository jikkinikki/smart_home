"""Turns what the user said into device commands and a spoken reply, and answers anything else they ask.

Voice: the recording goes through speech-to-text (Whisper, through OpenRouter), then the same as text,
and the reply is spoken with Fish Audio.

One OpenRouter call gets the home (every connected device: id, name, room, current state, and the commands it can
run with their argument ranges) and what the user said, and answers with the commands to run and the reply.
The commands run through each device's run_command (devices/device_command.py). Only if one of them doesn't run is
there a second call, to correct the reply.

The last HISTORY_LENGTH exchanges are sent along, so the user can follow up ("that's too bright").
"""
import json
import time
from collections import deque

from sqlmodel import Session, select

from assistant.fish_tts import FishTTS
from assistant.openrouter_client import OpenRouterClient
from assistant.speaker_manager import SpeakerManager
from db.database import engine
from db.models import Room

HISTORY_LENGTH = 10

INSTRUCTIONS = """You are a voice assistant in a smart home. You get its devices and what the user said.
Each device has an id, name, room, its current state, and the commands it can run with their arguments.
history has your last exchanges with the user, oldest first: what they said, what you ran and what you replied.
Use it to understand follow-ups like "that's too much" or "turn it back on", but only act on what the user said now.

You can control the devices, and you can also answer anything else the user asks or talk with them, like any
assistant: general knowledge, explanations, advice, recipes, maths, jokes and so on. Answer those as well as you can
from your own knowledge. You have no internet, so for things that change, like the news, the weather or prices, say
you can't look them up rather than guessing.

Answer with JSON only, in this shape:
{"actions": [{"device_id": "...", "command": "...", "args": []}], "reply": "..."}

- actions: the commands to run. Only use device ids and commands from the list, with the arguments in the listed
  order and within their min and max. Empty when nothing should change, e.g. for a question or when a device
  already is how the user wants it.
- reply: what you say back. It's spoken aloud, so no lists or markdown. Keep it short: one or two sentences for
  device commands, a few more when a question needs it. Say what you did or answer the question.
  If the user asks a device to do something no device can do, say so."""


class VoiceAssistant:
    def __init__(self, device_handler, device_states, llm: OpenRouterClient | None = None):
        self.device_handler = device_handler
        self.device_states = device_states
        self.llm = llm or OpenRouterClient()
        self.speaker_manager = SpeakerManager()
        # Made when first needed, it fails without a Fish Audio key
        self._tts: FishTTS | None = None
        self.history: deque[dict] = deque(maxlen=HISTORY_LENGTH)

    def handle_audio(self, wav: bytes) -> dict:
        """The same as handle_text, for a recording of what the user said. Nothing is run when nothing was heard."""
        text = self.llm.transcribe(wav)

        if not text:
            return {"heard": "", "actions": [], "reply": "", "person": "", "voice": ""}

        return self.handle_text(text)

    def speak(self, text: str, voice: str | None = None) -> bytes:
        """The reply as audio, in settings.TTS_AUDIO_FORMAT. voice: a name from settings.VOICE_MODELS."""
        if self._tts is None:
            self._tts = FishTTS()

        return self._tts.synthesize(text, voice=voice or None)

    def handle_text(self, text: str) -> dict:
        """{"heard": text, "actions": [{"device_id", "device_name", "command", "args", "ran"}], "reply": "..."}"""
        person = self.speaker_manager.select_random()
        personality = person.build_system_prompt()
        system_prompt = f"{personality}\n\n{INSTRUCTIONS}"

        user_prompt = json.dumps({"devices": self.describe_home(), "history": self.describe_history(),
                                  "user_said": text}, ensure_ascii=False)
        answer = _parse_answer(self.llm.generate(system_prompt, user_prompt, response_format="json"))

        actions = [self.run_action(action) for action in _as_list(answer.get("actions"))]
        reply = str(answer.get("reply") or "")

        failed = [action for action in actions if not action["ran"]]
        if failed:
            reply = self.correct_reply(personality, text, reply, failed)

        self.history.append({"time": time.time(), "user_said": text, "actions": actions, "reply": reply})

        return {"heard": text, "actions": actions, "reply": reply, "person": person.name, "voice": person.voice_model}

    def describe_history(self) -> list[dict]:
        now = time.time()

        return [{
            "minutes_ago": round((now - exchange["time"]) / 60),
            "user_said": exchange["user_said"],
            "ran": [{"device": action["device_name"] or action["device_id"], "command": action["command"],
                     "args": action["args"]} for action in exchange["actions"] if action["ran"]],
            "reply": exchange["reply"],
        } for exchange in list(self.history)]

    def describe_home(self) -> list[dict]:
        """The devices the assistant can use: shown, connected and with commands."""
        with Session(engine) as session:
            room_names = {room.id: room.name for room in session.exec(select(Room)).all()}

        states = {state["id"]: state for state in self.device_states.get()}
        home = []

        for device in self.device_handler.getAllDevices():
            if device.hidden or not hasattr(device, "describe_commands") or not self.device_states.is_connected(device):
                continue

            state = {key: value for key, value in states.get(device.id, {}).items() if key not in ("id", "connected")}

            home.append({
                "id": device.id,
                "name": device.get_device_name(),
                "room": room_names.get(device.room_id),
                "state": state,
                "commands": device.describe_commands(),
            })

        return home

    def run_action(self, action) -> dict:
        """ran: False if the device or command doesn't exist, the arguments don't fit, or the device isn't connected."""
        if not isinstance(action, dict):
            action = {}

        device_id = str(action.get("device_id") or "")
        command = str(action.get("command") or "")
        args = _as_list(action.get("args"))

        device = self.device_handler.getDeviceById(device_id)
        found = device != "null" and device is not None and hasattr(device, "run_command")
        result = {"device_id": device_id, "device_name": device.get_device_name() if found else None,
                  "command": command, "args": args, "ran": False}

        if not found or device.hidden or not self.device_states.is_connected(device):
            return result

        with device.connection_lock:
            try:
                result["ran"] = device.run_command(command, *args)
            except Exception as exc:
                print(f"Couldn't run \"{command}\" on {device.get_device_name() or device.id}: {exc.__class__.__name__}: {exc}")
                self.device_states.mark_disconnected(device)

        return result

    def correct_reply(self, personality: str, text: str, reply: str, failed: list[dict]) -> str:
        """A reply that doesn't claim the commands that didn't run were done."""
        not_run = ", ".join(f"\"{action['command']}\" on {action['device_name'] or action['device_id']}" for action in failed)
        prompt = (f"The user said: {text}\nYou were going to reply: {reply}\n"
                  f"But these commands couldn't be run: {not_run}.\n"
                  "Write the reply again so it's true. Answer with the reply only.")

        return self.llm.generate(personality, prompt).strip() or reply


def _parse_answer(text: str) -> dict:
    """The model's JSON answer, {} if it isn't any. Some models wrap it in ```json fences."""
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")

    try:
        answer = json.loads(text)
    except ValueError:
        print(f"The assistant's answer isn't JSON: {text[:200]}")
        return {}

    return answer if isinstance(answer, dict) else {}


def _as_list(value) -> list:
    return value if isinstance(value, list) else []
