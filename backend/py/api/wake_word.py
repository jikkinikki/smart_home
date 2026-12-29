"""Devices stream what their microphone hears here, and are told when the wake word is heard.

Connect a WebSocket to ws://<backend pc>:8742/api/assistant/listen, one connection per microphone:
- Optional query parameters: sensitivity (1-100 %, default the saved one), sample_rate (default 16000)
- Send: binary messages of raw audio, 16-bit little-endian mono PCM
- Receive: {"heard": "hey jarvis"} when the wake word is heard,
           {"error": "..."} when the saved wake word can't be listened for (the audio keeps being accepted)
Text messages from the device are ignored for now.
"""
import numpy as np
from fastapi import APIRouter, Query, WebSocket
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/assistant", tags=["Assistant"])

BYTES_PER_SAMPLE = 2


@router.websocket("/listen")
async def listen_for_wake_word(
    websocket: WebSocket,
    sensitivity: int | None = Query(None, ge=1, le=100),
    sample_rate: int = Query(16000, ge=8000, le=48000),
):
    await websocket.accept()

    listener = websocket.app.state.wake_word_spotter.create_listener(sensitivity)
    reported_problem = ""
    # A message can end in the middle of a sample, its first byte waits for the next message
    unfinished_sample = b""

    while True:
        message = await websocket.receive()

        if message["type"] == "websocket.disconnect":
            return

        if not message.get("bytes"):
            continue

        audio = unfinished_sample + message["bytes"]
        whole_samples_end = len(audio) - len(audio) % BYTES_PER_SAMPLE
        unfinished_sample = audio[whole_samples_end:]

        samples = np.frombuffer(audio[:whole_samples_end], "<i2").astype(np.float32) / 32768

        # The model's work would hold up every other request if it ran here
        heard = await run_in_threadpool(listener.listen, samples, sample_rate)

        if heard:
            await websocket.send_json({"heard": heard})

        if listener.problem != reported_problem:
            reported_problem = listener.problem

            if reported_problem:
                await websocket.send_json({"error": reported_problem})
