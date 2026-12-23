"""Makes practice audio: many computer voices, plus rooms, microphones, noise, talking and music."""
import numpy as np
from piper_tts import PiperVoice, SynthesisConfig

RATE = 16000


class Voices:
    """The 904 speakers in Piper's LibriTTS-R voice. 124 are kept aside for testing only."""

    def __init__(self, model, rng):
        self.voice, self.rng = PiperVoice.load(model), rng
        order = np.random.default_rng(0).permutation(904)
        self.train, self.test = order[:780], order[780:]

    def say(self, text, speaker):
        """Speak with a random speed, expression and sometimes pitch. Returns floats at 16 kHz."""
        rng = self.rng
        parts = list(self.voice.synthesize(text, SynthesisConfig(
            speaker_id=int(speaker), length_scale=float(rng.uniform(0.75, 1.35)),
            noise_scale=float(rng.uniform(0.3, 0.9)), noise_w_scale=float(rng.uniform(0.4, 1.0)))))
        x = np.concatenate([p.audio_int16_array for p in parts]).astype(np.float32) / 32768
        pitch = rng.uniform(0.9, 1.1) if rng.random() < 0.5 else 1
        n = int(len(x) * RATE / parts[0].sample_rate * pitch)
        return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)


def trim(x):
    """Cut the silence off both ends, so we know exactly when the phrase stops."""
    loud = np.where(abs(x) > 0.02 * abs(x).max())[0]
    return x[loud[0]:loud[-1]]


def noise(n, rng):
    """One of five kinds of noise: hiss, rumble, softer hiss, beeps, or a noise that pulses."""
    kind, x, t = rng.integers(5), rng.normal(0, 1, n), np.arange(n) / RATE
    if kind == 1:
        x = np.cumsum(x)
        total = np.cumsum(np.pad(x, (200, 200), "edge"))
        x -= (total[400:] - total[:-400]) / 400
    elif kind == 2:
        f = np.fft.rfft(x)
        x = np.fft.irfft(f / np.maximum(np.arange(len(f)), 1) ** 0.5, n)
    elif kind == 3:
        x = x * 0.2 + sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * (np.sin(2 * np.pi * rng.uniform(0.5, 3) * t) > 0)
                          for f in rng.uniform(80, 900, 5))
    elif kind == 4:
        x = x * (np.sin(2 * np.pi * rng.uniform(0.3, 4) * t) + 1)
    return x / max(np.std(x), 1e-6)


def echo(x, rng):
    """Put the sound in a room, using a made up echo that fades out."""
    length = int(RATE * rng.uniform(0.05, 0.45))
    h = rng.normal(0, 1, length) * np.exp(-np.arange(length) / (length / 5))
    h[0] = rng.uniform(2, 12)  # how close the speaker is to the microphone
    n = len(x) + length
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(h, n), n)[:len(x) + length // 2]


def record(x, before, after, rng):
    """Make a clean voice sound like it came through a real microphone. Returns int16."""
    if rng.random() < 0.5:
        x = echo(x, rng)
    if rng.random() < 0.5:  # every microphone boosts and cuts different pitches
        f = np.fft.rfft(x)
        tone = np.interp(np.fft.rfftfreq(len(x), 1 / RATE), [0, 200, 1000, 3000, 5000, 8000], rng.uniform(0.25, 1.5, 6))
        x = np.fft.irfft(f * tone, len(x))
    x = x / max(abs(x).max(), 1e-4) * rng.uniform(0.04, 0.8)
    x = np.concatenate([np.zeros(int(before * RATE)), x, np.zeros(int(after * RATE))])
    if rng.random() < 0.8:
        level = np.sqrt(np.mean(x[x != 0] ** 2)) * 10 ** (-rng.uniform(5, 35) / 20)
    else:
        level = rng.uniform(0.0003, 0.002)
    return to_int16(x + noise(len(x), rng) * level)


def to_int16(x):
    return (np.clip(x, -1, 1) * 32767).astype(np.int16)


def music(n, rng):
    """A simple made up beat with chords, so no real songs are needed."""
    out, beat = np.zeros(n), 0.5
    for k in range(int(n / RATE / beat) + 1):
        start = int(k * beat * RATE)
        m = min(n - start, int(beat * RATE))
        if m <= 0:
            break
        t, root = np.arange(m) / RATE, [110, 146.8, 130.8, 164.8][k // 2 % 4]
        note = np.zeros(m)
        for harmonic, loud in enumerate((0.5, 0.35, 0.25, 0.2, 0.15, 0.1), 1):
            for step in (1, 1.26, 1.5):  # three notes make a chord
                note += loud * np.sin(2 * np.pi * root * step * harmonic * t) * np.exp(-t * 3)
        note += 2.2 * np.sin(2 * np.pi * 55 * t * np.exp(-t * 4)) * np.exp(-t * 12)  # kick drum
        note += 0.5 * rng.normal(0, 1, m) * np.exp(-t * 30)                          # hi hat
        out[start:start + m] += note
    return out / np.std(out)


class Backdrop:
    """Background sound: one or two people talking, music, or both."""

    def __init__(self, voices, texts, speakers, count, rng):
        clips = [voices.say(str(rng.choice(texts)), rng.choice(speakers)) for _ in range(count)]
        self.clips, self.rng = [c / np.std(c) for c in clips], rng

    def _talking(self, n):
        x = np.concatenate([self.clips[i] for i in self.rng.integers(len(self.clips), size=5)])
        x = np.resize(x, max(len(x), n + 8000))
        start = self.rng.integers(0, len(x) - n)
        return x[start:start + n]

    def make(self, n):
        pick = self.rng.random()
        if pick < 0.6:
            x = sum(self._talking(n) for _ in range(self.rng.integers(1, 3)))
        elif pick < 0.8:
            x = music(n, self.rng)
        else:
            x = music(n, self.rng) + self._talking(n)
        return x / max(np.std(x), 1e-6)

    def behind(self, voice, before, after, snr):
        """The voice with this in the background. snr is how much louder the voice is, in decibels."""
        x = record(voice, before, after, self.rng).astype(np.float32) / 32768
        start = int(before * RATE)
        level = np.sqrt(np.mean(x[start:start + len(voice)] ** 2)) * 10 ** (-snr / 20)
        x = x + self.make(len(x)) * level
        return to_int16(x / max(1, abs(x).max() / 0.95))
