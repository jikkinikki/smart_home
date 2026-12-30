"""Records what's said after the wake word, until the speaker pauses.

Speech is told apart from silence and noise with the silero voice activity model (through sherpa-onnx), so a quiet
room and a noisy one work the same. Runs offline.
"""
import io
import wave

import numpy as np
import sherpa_onnx

from config.paths import BACKEND_DIR

VAD_MODEL = BACKEND_DIR / "models" / "silero-vad" / "silero_vad.onnx"
VAD_SAMPLE_RATE = 16000

# This long without speech after speaking ends the command
PAUSE_SECONDS = 1.0
# Nothing said this long after the wake word: there's no command
WAIT_FOR_SPEECH_SECONDS = 5
MAX_SECONDS = 15


class CommandRecorder:
    def __init__(self, sample_rate: int):
        config = sherpa_onnx.VadModelConfig()
        config.silero_vad.model = str(VAD_MODEL)
        config.silero_vad.min_silence_duration = PAUSE_SECONDS
        config.sample_rate = VAD_SAMPLE_RATE
        config.num_threads = 1

        self._vad = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=MAX_SECONDS + 5)
        self._sample_rate = sample_rate
        self._chunks: list[np.ndarray] = []
        self._recorded_samples = 0

        self.heard_speech = False

    def add(self, samples: np.ndarray) -> bool:
        """samples: float32, -1 to 1. True once the command is over: a pause after speaking,
        nothing said for WAIT_FOR_SPEECH_SECONDS, or MAX_SECONDS reached."""
        self._chunks.append(samples)
        self._recorded_samples += len(samples)

        self._vad.accept_waveform(_resample(samples, self._sample_rate, VAD_SAMPLE_RATE))
        is_speaking = self._vad.is_speech_detected()

        if is_speaking:
            self.heard_speech = True

        seconds = self._recorded_samples / self._sample_rate

        if self.heard_speech and not is_speaking:
            return True

        if not self.heard_speech and seconds > WAIT_FOR_SPEECH_SECONDS:
            return True

        return seconds > MAX_SECONDS

    def to_wav(self) -> bytes:
        """The recording as a 16-bit mono WAV file."""
        samples = np.concatenate(self._chunks) if self._chunks else np.zeros(0, np.float32)
        pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")

        buffer = io.BytesIO()

        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(self._sample_rate)
            wav.writeframes(pcm.tobytes())

        return buffer.getvalue()


def _resample(samples: np.ndarray, from_rate: int, to_rate: int) -> np.ndarray:
    """Good enough for telling speech from silence, not for listening to."""
    if from_rate == to_rate or len(samples) == 0:
        return samples

    count = max(1, round(len(samples) * to_rate / from_rate))
    positions = np.linspace(0, len(samples) - 1, count)

    return np.interp(positions, np.arange(len(samples)), samples).astype(np.float32)
