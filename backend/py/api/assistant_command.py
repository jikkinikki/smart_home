"""Ask the assistant something in text, e.g. "turn on the lamps in the living room". The voice version builds on this.
Also what the assistant debugger page (frontend/src/views/AssistantDebug.vue) uses to try things by hand."""
import requests
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from config import settings

router = APIRouter(prefix="/assistant", tags=["Assistant"])

AUDIO_MEDIA_TYPES = {"mp3": "audio/mpeg", "wav": "audio/wav", "opus": "audio/ogg"}


class AssistantRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    # A name from settings.VOICE_MODELS, None = the default voice
    voice: str | None = None


class DeviceCommandRequest(BaseModel):
    device_id: str
    command: str
    args: list[int | float | bool | str] = []


# Not async: the OpenRouter call and the commands block, so FastAPI runs this in a thread
@router.post("/command")
def run_assistant_command(body: AssistantRequest, request: Request):
    try:
        return request.app.state.voice_assistant.handle_text(body.text)
    except (ValueError, RuntimeError, requests.RequestException) as exc:
        # No API key, OpenRouter answered with an error, or couldn't be reached
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/home")
def get_assistant_home(request: Request):
    """The devices exactly as the assistant gets them: id, name, room, state and commands."""
    return request.app.state.voice_assistant.describe_home()


@router.post("/run")
def run_device_command(body: DeviceCommandRequest, request: Request):
    """Runs one command on one device without the AI, the same way the assistant's actions run."""
    return request.app.state.voice_assistant.run_action(body.model_dump())


@router.post("/speak")
def speak(body: SpeakRequest, request: Request):
    """The text spoken with the assistant's voice (Fish Audio), as audio in settings.TTS_AUDIO_FORMAT."""
    try:
        audio = request.app.state.voice_assistant.speak(body.text, body.voice)
    except (ValueError, RuntimeError, requests.RequestException) as exc:
        # No Fish Audio key, an unknown voice, or Fish Audio answered with an error
        raise HTTPException(status_code=502, detail=str(exc))

    return Response(audio, media_type=AUDIO_MEDIA_TYPES.get(settings.TTS_AUDIO_FORMAT, "application/octet-stream"))
