# Smart Home

A self-hosted web app for controlling Tuya (Wi-Fi) and Innr (Zigbee) lamps on your local network, from any device on the Wi-Fi.

## Features

- Turn lamps on/off and set brightness, color temperature and color
- Group devices into rooms and control a whole room at once
- Drag sideways on a device card to change its brightness
- Find new devices from the app (Tuya cloud + Zigbee bridge)
- Wake word detection in the browser (sherpa-onnx), configurable from the app

## UI/UX

Built mobile-first, so it works like an app on your phone.

- **Instant feedback:** changes show right away, and are rolled back if a device doesn't respond
- **Quick control:** tap a device's icon to switch it, drag sideways across it to dim
- **Room overview:** each room's power button fills up to show how many of its lamps are on

<p>
  <img src="docs/screenshots/rooms.png" width="200" alt="Rooms">
  <img src="docs/screenshots/room.png" width="200" alt="Room control">
  <img src="docs/screenshots/manage-rooms.png" width="200" alt="Manage rooms">
</p>
<p>
  <img src="docs/screenshots/manage-devices.png" width="200" alt="Manage devices">
  <img src="docs/screenshots/assistant-settings.png" width="200" alt="Assistant settings">
</p>

## Tech stack

- **Backend:** Python, FastAPI, SQLModel (SQLite), [tinytuya](https://github.com/jasonacox/tinytuya), [bellows](https://github.com/zigpy/bellows)/[zigpy](https://github.com/zigpy/zigpy)
- **Frontend:** Vue 3, TypeScript, Vite

## Requirements

- Python 3.10+
- Node.js 22.18+ or 24.12+
- Tuya devices: a [Tuya IoT](https://iot.tuya.com/) cloud project linked to your Tuya/Smart Life account
- Innr devices: an EZSP Zigbee USB dongle

## Setup

```bash
# Backend
python -m venv venv
venv\Scripts\activate
pip install fastapi uvicorn sqlmodel tinytuya bellows zigpy requests
python backend/py/create_tables.py

# Frontend
npm install
npm install --prefix frontend
```

Copy `backend/py/config/keys.example.py` to `keys.py` and fill in your API keys (only needed for the voice assistant).

### Devices

**Tuya:** run the tinytuya wizard in the project root and enter your Tuya IoT credentials:

```bash
python -m tinytuya wizard
```

**Innr (Zigbee):** set `ZIGBEE_PORT` in `backend/py/config/settings.py`, then join the dongle to the bridge:

```bash
cd backend/py
python -m zigbee.zigbee_remote join
```

Then open **Manage devices** in the app and fetch the devices to add them.

## Usage

```bash
npm run dev
```

Starts the backend on port `8000` and the frontend on port `5173`. Open `http://localhost:5173`, or the network address Vite prints to use it from your phone.

## Configuration

Settings are in `backend/py/config/settings.py`, for example:

| Setting | Default | Description |
| --- | --- | --- |
| `DEVICE_STATE_REFRESH_SECONDS` | `10` | How often device states are read |
| `ZIGBEE_PORT` | `COM4` | Serial port of the Zigbee dongle |
| `OPENROUTER_MODEL` | `openai/gpt-4o-mini` | LLM used by the voice assistant |

## Project structure

```
backend/py/
  api/          REST endpoints
  devices/      Lamp classes (Tuya, Innr)
  control/      Device handler and state polling
  zigbee/       Zigbee dongle communication
  db/           Database models
frontend/src/
  views/        Pages
  components/   UI components
  composables/  Shared state and logic
```
