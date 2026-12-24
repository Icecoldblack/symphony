"""Text to speech (Piper) and speech to text (Whisper). Both run on this computer."""
import re
import threading
import time

import numpy as np

from audio import play
from phrases import HER_NAME
from settings import HOME, MAKER, MAKER_SOUNDS_LIKE, OWNER, OWNER_SOUNDS_LIKE, VOICE, WHISPER


class Speaker:
    def __init__(self, popup=None):
        from piper_tts import PiperVoice
        self.popup = popup
        self.voice = PiperVoice.load(HOME / "voices" / f"{VOICE}.onnx")

    def say(self, text: str):
        text = re.sub(r"[*_`#>]+", "", text).strip()  # symbols that should not be read aloud
        for name, sound in ((OWNER, OWNER_SOUNDS_LIKE), (MAKER, MAKER_SOUNDS_LIKE)):
            if name:
                text = re.sub(rf"\b{re.escape(name)}\b", lambda m: sound, text, flags=re.I)
        for part in self.voice.synthesize(text) if text else ():
            if self.popup:
                threading.Thread(target=self._pulse, args=(part.audio_int16_array, part.sample_rate), daemon=True).start()
            play(part.audio_int16_bytes, part.sample_rate)

    def _pulse(self, sound, rate):
        """Send her volume to the popup 15 times a second, so the dots move with her voice."""
        n, start = rate // 15, time.time() + 0.12
        volumes = [float(np.sqrt(np.mean(sound[i:i + n].astype(np.float32) ** 2))) for i in range(0, len(sound), n)]
        top = max(max(volumes, default=1), 1)
        for i, v in enumerate(volumes):
            time.sleep(max(0, start + i / 15 - time.time()))
            self.popup.send("LEVEL", f"{v / top:.2f}")


class Ears:
    def __init__(self):
        from faster_whisper import WhisperModel
        self.model = WhisperModel(WHISPER, device="cpu", compute_type="int8")

    def text(self, pcm: bytes) -> str:
        """Turn recorded sound into text, without her name at the front."""
        audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
        segments, _ = self.model.transcribe(audio, language="en", beam_size=1, vad_filter=True)
        said = " ".join(s.text.strip() for s in segments).strip()
        return re.sub(rf"^(hey[ ,]+)?{HER_NAME}[,.!? ]+", "", said, flags=re.I).strip()
