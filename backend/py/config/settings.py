# Project settings. API keys go in keys.py (gitignored), not here.

# ---------- Network ----------

# Announced on the network for devices to find (utils/network_announcer.py). Must match --port in package.json
BACKEND_PORT = 8742

# ---------- Fish Audio TTS ----------

TTS_ENGINE = "drama-3"
TTS_AUDIO_FORMAT = "mp3"   # mp3, wav, opus, pcm

# ---------- Device states ----------

# How often the devices' current values are read in the background (see control/device_states.py).
# A change made outside the app (wall switch, Tuya app) shows up within this time.
DEVICE_STATE_REFRESH_SECONDS = 10

# ---------- Zigbee remote (USB dongle joined to the Innr bridge) ----------

ZIGBEE_PORT = "COM4"
ZIGBEE_BAUDRATE = 115200

# ---------- OpenRouter LLM ----------

# Picks the commands and writes the reply (assistant/voice_assistant.py)
OPENROUTER_MODEL = "deepseek/deepseek-v4.1-flash"
OPENROUTER_API_BASE = "https://openrouter.ai/api/v1"

# Turns the spoken command into text (OpenRouter's /audio/transcriptions)
SPEECH_TO_TEXT_MODEL = "openai/whisper-large-v3-turbo"
SPEECH_TO_TEXT_PROVIDER = "deepinfra"
# ISO-639-1 code, e.g. "en" or "sv". None = Whisper works out the language itself.
SPEECH_TO_TEXT_LANGUAGE = None

# Voice models: name -> Fish Audio model id.
# Find ids with FishTTS().search_voice_models("narrator") or on fish.audio.
VOICE_MODELS = {
    "announcer": "56864186c8ee4e10920b4a102c27830b",
    # "narrator": "c70cfb98867a4bfb9ae20d2401257b92",
}
DEFAULT_VOICE = "announcer"

# Allowed [mood] tags. Drama 3 accepts any free-form [direction],
# but using a mood not listed here prints a warning.
MOODS = [
    # basic emotions
    "happy", "sad", "angry", "excited", "calm", "nervous", "confident", "surprised",
    "satisfied", "delighted", "scared", "worried", "upset", "frustrated", "depressed",
    "empathetic", "embarrassed", "disgusted", "moved", "proud", "relaxed", "grateful",
    "curious", "sarcastic",
    # advanced emotions
    "disdainful", "unhappy", "anxious", "hysterical", "indifferent", "uncertain",
    "doubtful", "confused", "disappointed", "regretful", "guilty", "ashamed", "jealous",
    "envious", "hopeful", "optimistic", "pessimistic", "nostalgic", "lonely", "bored",
    "contemptuous", "sympathetic", "compassionate", "determined", "resigned",
    # tones
    "in a hurry tone", "shouting", "screaming", "whispering", "soft tone", "emphasis",
    # sounds
    "laughing", "chuckling", "sobbing", "crying loudly", "sighing", "groaning",
    "panting", "gasping", "yawning", "snoring", "clear throat",
    "audience laughing", "background laughter", "crowd laughing",
    # pauses
    "break", "long-break",
]
