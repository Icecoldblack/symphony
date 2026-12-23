"""Microphone and speakers.

Windows 11 shares its microphone and speakers with Linux through a sound server called PulseAudio.
We use its two small command line tools: parec to record and pacat to play.
Nothing recorded is ever written to disk.
"""
import os
import queue
import subprocess
import threading
import time

import numpy as np

from settings import CHUNK, RATE

os.environ.setdefault("PULSE_SERVER", "unix:/mnt/wslg/PulseServer")

SECONDS_PER_CHUNK = CHUNK / RATE  # 0.08


def loudness(chunk: bytes) -> float:
    """Average volume of a piece of sound (0 is silence, normal talking is roughly 1000 to 5000)."""
    a = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
    return float(np.sqrt(np.mean(a * a))) if a.size else 0.0


class Mic:
    """Records all the time in the background and hands out 80 ms pieces."""

    def __init__(self):
        self.q: queue.Queue[bytes] = queue.Queue(maxsize=400)  # about 32 seconds
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        size = CHUNK * 2  # two bytes per sample
        while True:
            p = subprocess.Popen(
                ["parec", "--format=s16le", f"--rate={RATE}", "--channels=1", "--latency-msec=80"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            while len(data := p.stdout.read(size)) == size:
                try:
                    self.q.put_nowait(data)
                except queue.Full:
                    self.flush()  # nobody was reading, so the old sound is useless
            p.wait()
            time.sleep(2)  # the microphone went away, so wait and try again

    def read(self) -> bytes:
        while True:
            try:
                return self.q.get(timeout=10)
            except queue.Empty:
                print("  (no sound from the microphone, still trying)", flush=True)

    def flush(self):
        """Throw away everything heard so far, for example her own voice."""
        while True:
            try:
                self.q.get_nowait()
            except queue.Empty:
                return


def play(pcm: bytes, rate: int):
    """Play raw sound and wait until it is finished."""
    subprocess.run(["pacat", "--playback", "--format=s16le", f"--rate={rate}", "--channels=1"],
                   input=pcm, stderr=subprocess.DEVNULL)


def chime():
    """A short soft beep that means she is listening. Plays in the background."""
    t = np.arange(int(0.12 * 22050)) / 22050
    tone = np.sin(2 * np.pi * 880 * t) * np.hanning(t.size) * 6000
    threading.Thread(target=play, args=(tone.astype(np.int16).tobytes(), 22050), daemon=True).start()


def record_request(mic, room_noise, wait_seconds, popup=None):
    """Record one spoken request. Returns None if nobody starts talking in time.

    Anything clearly louder than the room counts as talking. Recording stops after
    about a second of quiet, or after 30 seconds.
    """
    level = min(max(250.0, room_noise * 2.5), 2500.0)
    frames, loud, quiet, started = [], 0, 0, False
    for i in range(int(30 / SECONDS_PER_CHUNK)):
        c = mic.read()
        frames.append(c)
        volume = loudness(c)
        if popup:  # make the dots move with your voice
            popup.send("LEVEL", f"{min(1.0, max(0.0, volume - level / 2) / (level * 3)):.2f}")
        if volume > level:
            loud, quiet = loud + 1, 0
            started = started or loud >= 3  # three in a row, so a click does not count
        else:
            loud, quiet = 0, quiet + 1
        if started and quiet >= 14:
            break
        if not started and i * SECONDS_PER_CHUNK >= wait_seconds:
            return None
    return b"".join(frames)
