"""Ask the assistant something in text, e.g. "turn on the lamps in the living room". The voice version builds on this.
Also what the assistant debugger page (frontend/src/views/AssistantDebug.vue) uses to try things by hand."""
import requests
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix="/assistant", tags=["Assistant"])


class AssistantRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)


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
