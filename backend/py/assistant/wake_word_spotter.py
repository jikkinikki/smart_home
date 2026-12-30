"""Listens for the wake word in audio that devices stream to the backend, e.g. a smart home microphone.

The same model and settings as the frontend's src/composables/useWakeWord.ts (sherpa-onnx keyword spotting,
English model sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01), for devices that can't run it themselves.
Runs fully offline.

One WakeWordSpotter holds the model, shared by every microphone. Each microphone gets its own WakeWordListener.
"""
import os
import threading

import numpy as np
import sherpa_onnx

from assistant.keyword_tokens import load_keyword_vocabulary, to_clean_phrase, to_keyword_tokens
from config.paths import BACKEND_DIR

MODEL_DIR = BACKEND_DIR / "models" / "sherpa-onnx-kws"
MODEL_SAMPLE_RATE = 16000

# The sensitivity that gives the model's own default settings (threshold 0.25, boost 1)
MODEL_DEFAULT_SENSITIVITY = 25
# The boost at 1 %. sherpa-onnx's docs: the larger the boost, the easier the wake word triggers
EASIEST_BOOST = 8


def to_detection_settings(sensitivity_percent: int) -> tuple[float, float]:
    """The sensitivity moves two of the model's settings together, returned as (threshold, boost):
    - threshold: how sure the model must be before it reports the wake word, 0.01-0.99
    - boost: how much the wake word is favored over other speech. 8 at 1 %, 1 at 25 %, 0.125 at 100 %,
      which reaches further than the threshold alone at both ends.
    """
    threshold = min(0.99, max(0.01, sensitivity_percent / 100))

    if sensitivity_percent < MODEL_DEFAULT_SENSITIVITY:
        boost = EASIEST_BOOST ** ((MODEL_DEFAULT_SENSITIVITY - sensitivity_percent) / (MODEL_DEFAULT_SENSITIVITY - 1))
    else:
        boost = 2 ** ((MODEL_DEFAULT_SENSITIVITY - sensitivity_percent) / 25)

    return threshold, boost


class WakeWordSpotter:
    def __init__(self, wake_word: str, sensitivity: int):
        self._vocabulary = load_keyword_vocabulary(MODEL_DIR / "bpe.vocab")
        self._model = sherpa_onnx.KeywordSpotter(
            tokens=str(MODEL_DIR / "tokens.txt"),
            encoder=str(MODEL_DIR / "encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx"),
            decoder=str(MODEL_DIR / "decoder-epoch-12-avg-2-chunk-16-left-64.onnx"),
            joiner=str(MODEL_DIR / "joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx"),
            # No shared keywords: each listener's stream brings its own wake word and sensitivity
            keywords_file=os.devnull,
            num_threads=1,
            max_active_paths=4,
            num_trailing_blanks=1,
        )
        # The model is shared by every microphone, so one listener uses it at a time
        self._model_lock = threading.Lock()

        self.wake_word = wake_word
        self.sensitivity = sensitivity

    def set_settings(self, wake_word: str, sensitivity: int) -> None:
        """Every listener picks the new settings up with its next audio."""
        self.wake_word = wake_word
        self.sensitivity = sensitivity

    def create_listener(self, sensitivity: int | None = None) -> "WakeWordListener":
        """sensitivity: the microphone's own (1-100 %), None follows the saved one."""
        return WakeWordListener(self, sensitivity)

    def to_keyword_tokens(self, phrase: str) -> list[str] | None:
        return to_keyword_tokens(phrase, self._vocabulary)

    def create_stream(self, keywords: str):
        """Raises ValueError if the model can't listen for the keywords."""
        with self._model_lock:
            return self._model.create_stream(keywords)

    def hears_keyword(self, stream, samples: np.ndarray, sample_rate: int) -> bool:
        with self._model_lock:
            # The model resamples to its own 16 kHz
            stream.accept_waveform(sample_rate, samples)

            while self._model.is_ready(stream):
                self._model.decode_stream(stream)

                if self._model.get_result(stream):
                    # Start over, otherwise the same words would be reported again
                    self._model.reset_stream(stream)
                    return True

        return False


class WakeWordListener:
    """Listens to one microphone. Not for use from several threads at once."""

    def __init__(self, spotter: WakeWordSpotter, sensitivity: int | None):
        self._spotter = spotter
        self._own_sensitivity = sensitivity

        self._listening_for: tuple[str, int] | None = None
        self._stream = None

        # Why the model can't listen for the wake word in the settings, "" if it can
        self.problem = ""

    def listen(self, samples: np.ndarray, sample_rate: int = MODEL_SAMPLE_RATE) -> str | None:
        """samples: float32, -1 to 1. Returns the wake word if it was heard in them."""
        self._follow_settings()

        if self._stream is None or not self._spotter.hears_keyword(self._stream, samples, sample_rate):
            return None

        return self._listening_for[0]

    def _follow_settings(self) -> None:
        """Replaces the stream when the wake word or sensitivity has changed."""
        settings = (self._spotter.wake_word, self._own_sensitivity or self._spotter.sensitivity)

        if settings == self._listening_for:
            return

        self._listening_for = settings
        self._stream = None

        phrase = to_clean_phrase(settings[0])
        tokens = self._spotter.to_keyword_tokens(phrase)

        if not tokens:
            self.problem = f'The model can\'t listen for "{phrase}", pick another wake word in the assistant settings'
            return

        threshold, boost = to_detection_settings(settings[1])
        # "▁HE Y ▁JA R VI S :1.0 #0.25 @hey_jarvis", the same as the frontend's keywords
        keywords = f"{' '.join(tokens)} :{boost} #{threshold} @{phrase.replace(' ', '_')}"

        try:
            self._stream = self._spotter.create_stream(keywords)
        except ValueError:
            self.problem = f'The model can\'t listen for "{phrase}"'
            return

        self.problem = ""
