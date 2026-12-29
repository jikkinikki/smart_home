"""Ask the assistant something in text, e.g. "turn on the lamps in the living room". The voice version builds on this."""
import requests
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix="/assistant", tags=["Assistant"])


class AssistantRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)


# Not async: the OpenRouter call and the commands block, so FastAPI runs this in a thread
@router.post("/command")
def run_assistant_command(body: AssistantRequest, request: Request):
    try:
        return request.app.state.voice_assistant.handle_text(body.text)
    except (ValueError, RuntimeError, requests.RequestException) as exc:
        # No API key, OpenRouter answered with an error, or couldn't be reached
        raise HTTPException(status_code=502, detail=str(exc))
