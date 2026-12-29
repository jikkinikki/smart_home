"""The assistant's settings, e.g. the wake word and its sensitivity. Saved in the database so every device uses the same ones."""
import re

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, field_validator
from sqlmodel import Session

from db.database import get_session
from db.models import AssistantSettings

router = APIRouter(prefix="/assistant-settings", tags=["Assistant settings"])

SETTINGS_ID = 1


class AssistantSettingsOut(BaseModel):
    wake_word: str
    wake_word_sensitivity: int


class AssistantSettingsIn(BaseModel):
    wake_word: str
    wake_word_sensitivity: int = Field(ge=1, le=100)

    @field_validator("wake_word")
    @classmethod
    def check_wake_word(cls, wake_word: str) -> str:
        wake_word = " ".join(wake_word.lower().split())

        # The wake word model only knows letters (and ' as in "o'clock")
        if not re.fullmatch(r"[a-z' ]{2,40}", wake_word):
            raise ValueError("Use 2-40 letters and spaces")
        return wake_word


@router.get("", response_model=AssistantSettingsOut)
def get_assistant_settings(session: Session = Depends(get_session)):
    # Not saved yet = the defaults
    return session.get(AssistantSettings, SETTINGS_ID) or AssistantSettings(id=SETTINGS_ID)


@router.put("", response_model=AssistantSettingsOut)
def save_assistant_settings(settings: AssistantSettingsIn, request: Request, session: Session = Depends(get_session)):
    saved = session.get(AssistantSettings, SETTINGS_ID) or AssistantSettings(id=SETTINGS_ID)
    saved.wake_word = settings.wake_word
    saved.wake_word_sensitivity = settings.wake_word_sensitivity

    session.add(saved)
    session.commit()
    session.refresh(saved)

    # Microphones streaming to the backend switch to the new settings right away
    request.app.state.wake_word_spotter.set_settings(saved.wake_word, saved.wake_word_sensitivity)

    return saved
