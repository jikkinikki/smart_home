import threading
from contextlib import asynccontextmanager

import control.device_commands as dc
import control.device_handler as dh

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api import assistant_command, assistant_settings, db_devices, device_refetch, devices, assistant_voice, rooms
from api.assistant_settings import SETTINGS_ID
from config.settings import BACKEND_PORT
from assistant.voice_assistant import VoiceAssistant
from assistant.wake_word_spotter import WakeWordSpotter
from db.database import engine
from db.models import AssistantSettings
from sqlmodel import Session
from control.device_refetch import DeviceRefetch
from control.device_states import DeviceStates
from utils.network_announcer import NetworkAnnouncer
from utils.startup_reporter import StartupReporter


def multithread(func):
    thread = threading.Thread(target=func, daemon=True)
    thread.start()
    return thread


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize smart home system
    device_handler = dh.DeviceHandler()
    device_commands = dc.DeviceCommands(device_handler)

    device_commands.set_device_selector("all")

    # Share instances with API routers
    app.state.device_handler = device_handler
    app.state.device_commands = device_commands
    app.state.device_refetch = DeviceRefetch(device_handler)
    app.state.device_states = DeviceStates(device_handler)
    app.state.device_states.start()

    StartupReporter(device_handler).start()

    with Session(engine) as session:
        settings = session.get(AssistantSettings, SETTINGS_ID) or AssistantSettings(id=SETTINGS_ID)
    app.state.wake_word_spotter = WakeWordSpotter(settings.wake_word, settings.wake_word_sensitivity)
    app.state.voice_assistant = VoiceAssistant(device_handler, app.state.device_states)

    # So devices on the wifi find the backend without its IP address
    network_announcer = NetworkAnnouncer(BACKEND_PORT, {"voice_path": app.url_path_for("listen_for_voice_commands")})
    await network_announcer.start()

    yield

    await network_announcer.stop()


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(devices.router, prefix="/api")
app.include_router(db_devices.router, prefix="/api")
app.include_router(device_refetch.router, prefix="/api")
app.include_router(rooms.router, prefix="/api")
app.include_router(assistant_settings.router, prefix="/api")
app.include_router(assistant_voice.router, prefix="/api")
app.include_router(assistant_command.router, prefix="/api")