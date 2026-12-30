"""Voice commands: devices stream what their microphone hears here, and get the assistant's answer back.

Connect a WebSocket to ws://<backend pc>:8742/api/assistant/listen, one connection per microphone.
Devices on the same wifi find the backend's address with mDNS, see utils/network_announcer.py.
The full documentation for people making microphones: docs/microphone-api.md

Optional query parameters:
- sensitivity: the wake word sensitivity for this microphone (1-100 %), default the saved one
- sample_rate: of the audio sent, default 16000
- detect_wake_word: false when the device listens for the wake word itself and sends {"type": "listen"} instead

Send:
- Binary messages: raw audio, 16-bit little-endian mono PCM, all the time
- {"type": "listen"}: record a command now, without the wake word (e.g. a button, or the device heard the wake word)

Receive, every text message has a "type":
- {"type": "state", "state": "listening" | "recording" | "thinking"}: waiting for the wake word / recording the
  command until a pause / working out and speaking the answer (audio sent meanwhile is ignored)
- {"type": "wake_word_detected", "wake_word": "hey jarvis"}: recording starts
- {"type": "answer", "heard", "actions", "reply", "person", "voice", "audio_format": "mp3"}: what was understood and
  done. When reply isn't empty, a binary message with the reply spoken (in audio_format) follows.
- {"type": "error", "code": ERROR_..., "message": "..."}
"""
import asyncio
import json

import numpy as np
from fastapi import APIRouter, Query, WebSocket
from starlette.concurrency import run_in_threadpool

from assistant.command_recorder import CommandRecorder
from config import settings

router = APIRouter(prefix="/assistant", tags=["Assistant"])

BYTES_PER_SAMPLE = 2

# Nothing was said after the wake word or the listen message
ERROR_NO_COMMAND = "no_command"
# The saved wake word can't be listened for, e.g. a word the model doesn't know
ERROR_WAKE_WORD_UNAVAILABLE = "wake_word_unavailable"
# Understanding or carrying out the command failed, e.g. OpenRouter didn't answer
ERROR_ANSWER_FAILED = "answer_failed"
# The answer was sent, but speaking the reply failed, so no audio follows
ERROR_SPEECH_FAILED = "speech_failed"


@router.websocket("/listen")
async def listen_for_voice_commands(
    websocket: WebSocket,
    sensitivity: int | None = Query(None, ge=1, le=100),
    sample_rate: int = Query(16000, ge=8000, le=48000),
    detect_wake_word: bool = True,
):
    await websocket.accept()

    wake_word_listener = websocket.app.state.wake_word_spotter.create_listener(sensitivity)
    assistant = websocket.app.state.voice_assistant

    recorder: CommandRecorder | None = None
    answering: asyncio.Task | None = None
    reported_problem = ""
    # A message can end in the middle of a sample, its first byte waits for the next message
    unfinished_sample = b""

    async def send_state(state: str):
        await websocket.send_json({"type": "state", "state": state})

    async def send_error(code: str, message: str):
        await websocket.send_json({"type": "error", "code": code, "message": message})

    async def answer(wav: bytes):
        try:
            # The AI, the commands and the speech all block, so they run in a thread
            result = await run_in_threadpool(assistant.handle_audio, wav)
            await websocket.send_json({"type": "answer", **result, "audio_format": settings.TTS_AUDIO_FORMAT})

            if result["reply"]:
                try:
                    await websocket.send_bytes(await run_in_threadpool(assistant.speak, result["reply"], result["voice"]))
                except Exception as exc:
                    await send_error(ERROR_SPEECH_FAILED, f"Couldn't speak the reply ({exc})")

        except Exception as exc:
            await send_error(ERROR_ANSWER_FAILED, f"Couldn't answer ({exc})")

        await send_state("listening")

    async def start_recording():
        nonlocal recorder
        recorder = CommandRecorder(sample_rate)
        await send_state("recording")

    await send_state("listening")

    try:
        while True:
            message = await websocket.receive()

            if message["type"] == "websocket.disconnect":
                return

            is_answering = answering is not None and not answering.done()

            if message.get("text"):
                if _is_listen_request(message["text"]) and recorder is None and not is_answering:
                    await start_recording()
                continue

            if not message.get("bytes") or is_answering:
                continue

            audio = unfinished_sample + message["bytes"]
            whole_samples_end = len(audio) - len(audio) % BYTES_PER_SAMPLE
            unfinished_sample = audio[whole_samples_end:]

            samples = np.frombuffer(audio[:whole_samples_end], "<i2").astype(np.float32) / 32768

            if recorder is not None:
                if await run_in_threadpool(recorder.add, samples):
                    finished, recorder = recorder, None

                    if finished.heard_speech:
                        await send_state("thinking")
                        answering = asyncio.create_task(answer(finished.to_wav()))
                    else:
                        await send_error(ERROR_NO_COMMAND, "No command was said")
                        await send_state("listening")
                continue

            if not detect_wake_word:
                continue

            # The model's work would hold up every other request if it ran here
            heard = await run_in_threadpool(wake_word_listener.listen, samples, sample_rate)

            if heard:
                await websocket.send_json({"type": "wake_word_detected", "wake_word": heard})
                await start_recording()

            if wake_word_listener.problem != reported_problem:
                reported_problem = wake_word_listener.problem

                if reported_problem:
                    await send_error(ERROR_WAKE_WORD_UNAVAILABLE, reported_problem)

    finally:
        # Gone mid-answer: the commands already sent still run, there's just no one to tell
        if answering is not None:
            answering.cancel()


def _is_listen_request(text: str) -> bool:
    try:
        return json.loads(text).get("type") == "listen"
    except (ValueError, AttributeError):
        return False
