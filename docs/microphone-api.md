# Microphone API

How a microphone device (e.g. an ESP32) talks to the smart home assistant: it streams what it hears over a WebSocket,
and gets back events (wake word detected, recording, thinking), what the assistant did, and the spoken reply as audio.

Everything happens on one WebSocket connection per microphone. Several microphones can be connected at the same time.

## 1. Finding the backend

The backend runs on a PC on the same wifi and announces itself with mDNS, so the device doesn't need a fixed IP.

| What | Value |
|---|---|
| mDNS service | `_smarthome._tcp` |
| TXT record `voice_path` | The WebSocket path, `/api/assistant/listen` |
| Host name | `smart-home-backend.local` |
| Port | `8742` (also in the service record) |

ESP32 (Arduino, `ESPmDNS`):

```cpp
#include <ESPmDNS.h>

MDNS.begin("kitchen-mic");                     // this device's own mDNS name, anything
if (MDNS.queryService("smarthome", "tcp") > 0) {
    IPAddress ip  = MDNS.address(0);           // MDNS.IP(0) on Arduino-ESP32 core 2.x
    uint16_t port = MDNS.port(0);
    String path   = MDNS.txt(0, "voice_path");
}
```

Or only the address: `MDNS.queryHost("smart-home-backend")`.

The PC's IP can change. Look the backend up again whenever the connection fails or drops, instead of storing the IP.

## 2. Connecting

```
ws://<ip>:<port><voice_path>?sample_rate=16000
```

Plain `ws://` (no TLS) and no authentication: it's for the local network only.

Optional query parameters:

| Parameter | Default | Meaning |
|---|---|---|
| `sample_rate` | `16000` | Sample rate of the audio you send, 8000-48000. 16000 is recommended: it's what the models use. |
| `sensitivity` | the saved setting | This microphone's own wake word sensitivity, 1-100. **Lower triggers more easily**, higher is stricter. |
| `detect_wake_word` | `true` | `false` if the device detects the wake word itself (or uses a button) and sends `{"type": "listen"}` instead. |

An invalid parameter (e.g. `sample_rate=4000`) makes the server close the connection right away with close code
`1008`.

On connecting, the server sends `{"type": "state", "state": "listening"}`.

## 3. What the device sends

### Audio: binary messages, all the time

- Raw PCM: **signed 16-bit, little-endian, mono**, at `sample_rate`. No header, not WAV.
- Send continuously from connecting until disconnecting, also while the assistant is thinking or replying (that
  audio is ignored, so the device doesn't need to pause).
- Any message size works, and a message may even end in the middle of a sample. 20-100 ms per message is a good size:
  640-3200 bytes at 16 kHz.
- I2S MEMS microphones like the INMP441 deliver 32-bit frames with the sample in the top bits: convert each to int16,
  e.g. `(int16_t)(raw >> 16)`, and add gain if the level is low. Several microphones: mix them down to one channel.

### Listen now: a text message

```json
{"type": "listen"}
```

Records a command right away, without the wake word. Use it for a button, or when the device detected the wake word
itself (with `detect_wake_word=false`). Ignored while a command is being recorded or answered.

## 4. What the server sends

Every text message is JSON with a `type`. Ignore types you don't know, more may be added.

### `state`

```json
{"type": "state", "state": "listening"}
```

| `state` | Meaning |
|---|---|
| `listening` | Waiting for the wake word (or for `{"type": "listen"}`). Sent on connecting and after every command. |
| `recording` | Recording the command. Ends when the speaker pauses for 2 seconds, after 5 seconds without speech, or after 30 seconds. |
| `thinking` | The command is being transcribed, carried out and the reply spoken. |

### `wake_word_detected`

```json
{"type": "wake_word_detected", "wake_word": "hey bixby"}
```

The wake word was just heard. Always followed right away by `state: recording`. Only sent when the server listens
for the wake word (`detect_wake_word=true`). This is the moment to give feedback, e.g. light an LED or beep.

### `answer`

```json
{
  "type": "answer",
  "heard": "turn on the lights in the living room",
  "actions": [
    {"device_id": "bf12...", "device_name": "Living room lamp", "command": "turn on", "args": [], "ran": true}
  ],
  "reply": "The living room lamp is on.",
  "person": "Ava",
  "voice": "announcer",
  "audio_format": "mp3"
}
```

| Field | Meaning |
|---|---|
| `heard` | What was understood from the recording (speech to text). Empty if nothing was understood. |
| `actions` | The commands the assistant ran on devices. Empty for a question, or when nothing needed changing. |
| `actions[].ran` | `false` if the command couldn't be run (e.g. the device is offline). The reply then says so. |
| `reply` | The reply as text. Can be empty, e.g. when nothing was understood. |
| `person`, `voice` | Which assistant personality answered, and its voice. Informational. |
| `audio_format` | Format of the reply audio that follows: `mp3`. |

**When `reply` isn't empty, the next message is a binary message with the reply spoken** (see below), unless speaking
it fails, which gives an `error` with code `speech_failed` instead.

### Reply audio: a binary message

The reply spoken, as one complete MP3 file (in `audio_format`), typically 20-150 KB. Read the sample rate and channels
from the MP3 frame headers instead of assuming them. The only binary messages the server sends are reply audio.

WebSocket libraries can deliver a large binary message in fragments (e.g. `esp_websocket_client` gives
`payload_offset` and `payload_len`): collect them until the message is complete, or stream them into the MP3 decoder.

### `error`

```json
{"type": "error", "code": "no_command", "message": "No command was said"}
```

Switch on `code`. `message` is for logs and people, and its wording may change.

| `code` | Meaning | What follows |
|---|---|---|
| `no_command` | Nothing was said after the wake word or `listen`. | `state: listening` |
| `answer_failed` | Understanding or carrying out the command failed, e.g. the AI service didn't answer. | `state: listening` |
| `speech_failed` | The `answer` was sent, but speaking the reply failed, so no audio comes. | `state: listening` |
| `wake_word_unavailable` | The saved wake word can't be listened for (e.g. a word the model doesn't know). The connection stays open but the wake word is never detected; `{"type": "listen"}` still works. | Nothing, it's sent once |

## 5. A whole command, in order

With the wake word detected on the server:

```
→ (connect)
← {"type": "state", "state": "listening"}
→ audio, audio, audio ...                      "Hey Bixby, turn on the living room lamp"
← {"type": "wake_word_detected", "wake_word": "hey bixby"}
← {"type": "state", "state": "recording"}
→ audio, audio ...                             (2 seconds of silence ends the command)
← {"type": "state", "state": "thinking"}
← {"type": "answer", "heard": "...", "actions": [...], "reply": "...", "audio_format": "mp3"}
← (binary: the reply as MP3)
← {"type": "state", "state": "listening"}
```

The final `listening` comes right after the audio is sent, not after the device has finished playing it.

With a button, or the device's own wake word detection (`detect_wake_word=false`):

```
→ {"type": "listen"}
← {"type": "state", "state": "recording"}
... the same from here
```

Expect roughly 4-7 seconds from the end of the command to the reply audio.

## 6. Good to know

- **Context:** the assistant remembers the last 10 commands, shared by every microphone, so follow-ups like
  "that's too bright" work.
- **Reconnecting:** if the connection drops, look the backend up again with mDNS and reconnect after a short delay.
  A command being answered when the connection drops is still carried out.
- **Text instead of voice:** `POST http://<ip>:<port>/api/assistant/command` with `{"text": "turn on the lamp"}` returns
  the same fields as `answer` (without `type` and `audio_format`), and no audio.
