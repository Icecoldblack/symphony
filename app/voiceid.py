"""Teaches Symphony one person's voice, so "Hey Symphony" only works for them.

Only a numeric voiceprint is saved, in ~/.symphony/voiceprint.json. The recordings are not kept.
This is a convenience, not a lock: a recording or a very similar voice can get through.
"""
import collections
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))  # find our own files even in Python's safe mode

import numpy as np

from settings import HOME

SAVED = HOME / "voiceprint.json"
MODELS = ("speaker_a.onnx", "speaker_b.onnx")
LOWEST, HIGHEST = 0.36, 0.44  # range for the cutoff that is fitted to each person
WINDOW = 25  # 80 ms pieces kept before the wake word fires, so 2 seconds


def unit(v):
    return v / max(float(np.linalg.norm(v)), 1e-9)


def trim(x):
    """Cut the quiet parts off both ends."""
    if x.size < 640:
        return x
    e = np.array([np.sqrt(np.mean(x[i:i + 320].astype(float) ** 2)) for i in range(0, x.size - 319, 320)])
    k = np.where(e > max(e.max() * 0.08, np.percentile(e, 10) * 2))[0]
    return x[max(0, k[0] - 3) * 320:(k[-1] + 4) * 320] if k.size else x


class VoiceID:
    def __init__(self):
        import sherpa_onnx as so
        self.models = [so.SpeakerEmbeddingExtractor(so.SpeakerEmbeddingExtractorConfig(
            model=str(HOME / m), num_threads=2)) for m in MODELS]
        self.me, self.limit = None, HIGHEST

    @classmethod
    def load(cls):
        """Return a ready checker, or None when no voice has been taught."""
        try:
            d = json.loads(SAVED.read_text())
            v = cls()
            v.me, v.limit = np.atleast_2d(d.get("prints") or d["print"]), min(float(d["limit"]), 0.58)
            return v
        except FileNotFoundError:
            return None
        except Exception as e:
            print(f"  (voice check is off: {type(e).__name__}: {e})", flush=True)
            return None

    def print_of(self, pcm: bytes):
        """Turn a voice into a list of numbers. Two models are joined because together they make fewer mistakes."""
        x = trim(np.frombuffer(pcm, dtype=np.int16)).astype(np.float32) / 32768
        out = []
        for m in self.models:
            s = m.create_stream()
            s.accept_waveform(16000, x)
            s.input_finished()
            out.append(unit(np.array(m.compute(s))))
        return unit(np.concatenate(out))

    def score(self, pcm: bytes) -> float:
        """Best match over a longer and a shorter piece of sound, so noise just before doesn't count."""
        return max(float(np.max(self.me @ self.print_of(p))) for p in (pcm, pcm[-41600:]))


def in_a_room(pcm: bytes, seed: int) -> bytes:
    """The same words as they would sound from across an echoey room."""
    r = np.random.default_rng(seed)
    x = np.frombuffer(pcm, np.int16).astype(np.float32)
    n = int(16000 * r.uniform(0.2, 0.5))
    echo = r.normal(0, 1, n) * np.exp(-np.arange(n) / (n / 5))
    echo[0] = r.uniform(2, 5)
    size = len(x) + n
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(echo, size), size)[:len(x)]
    return (y / max(float(np.abs(y).max()), 1) * 6000).astype(np.int16).tobytes()


def hear(mic, wake, seconds=60):
    """Wait for one "Hey Symphony" and return its sound, or None after a while."""
    wake.reset()
    mic.flush()
    recent = collections.deque(maxlen=WINDOW)
    end = time.time() + seconds
    while time.time() < end:
        c = mic.read()
        recent.append(c)
        if wake.heard(c):
            return b"".join(recent)
    return None


def teach():
    from audio import Mic
    from wakeword import Wake
    was_on = SAVED.exists()
    print("\nTeach Symphony your voice")
    print("  1 = learn my voice (recommended setting)")
    print("  2 = learn my voice, strict (fewer strangers get in, but it may ignore you more often)")
    print("  3 = answer to anyone" + ("" if was_on else " (how it is now)"))
    print("Type 1, 2 or 3 and press Enter:", flush=True)
    pick = sys.stdin.readline().strip()
    if pick == "3":
        SAVED.unlink(missing_ok=True)
        print("Okay. Symphony will answer to anyone, and your voiceprint is deleted.")
        return 0

    v = VoiceID()
    wake = Wake()
    mic = Mic()
    print("\nYou'll say \"Hey Symphony\" 10 times. Do it alone in a quiet room, using the way you really talk.\n", flush=True)
    ways = ["normally"] * 3 + ["a bit quieter", "a bit louder", "faster", "from farther away", "from farther away", "normally", "normally"]
    prints, rooms = [], []
    for i, way in enumerate(ways, 1):
        print(f"  {i} of {len(ways)}: say \"Hey Symphony\" {way}...", end=" ", flush=True)
        pcm = hear(mic, wake)
        if pcm is None:
            print("\nSTOPPED: I didn't hear it for a minute. Nothing was changed.")
            return 1
        prints.append(v.print_of(pcm))
        rooms += [v.print_of(in_a_room(pcm, i)), v.print_of(in_a_room(pcm, i + 100))]
        print("got it", flush=True)
        time.sleep(0.7)
    # leave out samples that don't sound like the rest, such as someone else talking
    middle = unit(np.median(prints, axis=0))
    keep = [i for i, p in enumerate(prints) if middle @ p >= 0.40]
    good = [prints[i] for i in keep]
    if len(good) < 7:
        print("\nSTOPPED: those recordings didn't match each other well. Try again somewhere quieter. Nothing was changed.")
        return 1
    far = unit(np.mean([rooms[2 * i + k] for i in keep for k in (0, 1)], axis=0))
    v.me = np.stack([unit(np.mean(good, axis=0)), far])

    print("\nNow a test. Say \"Hey Symphony\" 4 more times, the way you normally would.", flush=True)
    tests = []
    for i in range(4):
        pcm = hear(mic, wake)
        if pcm is None:
            break
        tests.append(v.score(pcm))
        print(f"  heard you (match {tests[-1]:.2f})", flush=True)
        time.sleep(0.7)
    # Set the cutoff a little under how well this person really matches, within safe bounds
    scores = sorted(tests)
    if len(scores) < 4 or scores[1] < LOWEST:
        print("\nSTOPPED: it didn't recognize you reliably, so nothing was changed. Try again somewhere quieter.")
        return 1
    limit = min(max(scores[0] - 0.10, LOWEST), HIGHEST) + (0.08 if pick == "2" else 0)
    print(f"  She'll need a match of {limit:.2f} to answer.")
    with open(os.open(SAVED, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w") as f:
        json.dump({"prints": [[round(float(x), 6) for x in p] for p in v.me], "limit": limit}, f)
    os.chmod(SAVED, 0o600)
    print("\nDone. \"Hey Symphony\" now only works for your voice.")
    return 0


if __name__ == "__main__":
    sys.exit(teach())
