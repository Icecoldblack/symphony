"""Knows what the laptop is playing, so music and videos don't confuse her.

A small Windows program (windows/listen.ps1) sends us the laptop's own sound. It is used for two things:
  1. If the microphone picked up the same sound, it came from the speakers and not from you, so she
     ignores it.
  2. While you talk to her, she turns the other apps down and then back up again.
The sound is only compared. It stays in memory for half a minute and is never saved or written down.
"""
import subprocess
import threading
import time

import numpy as np

from settings import CHUNK, HOME, RATE, WINDOWS

STEP = 320                 # compare in steps of 20 ms
KEEP = 36                  # seconds of the laptop's sound to remember
EARLY, LATE = 10, 60       # how many steps the microphone can be ahead of, or behind, the laptop's own copy
SAME = 0.64                # how alike two sounds have to be to call them the same
SAME_ASKED = 0.57          # the same while she is listening to you, when the music is already turned down
QUIET = 20.0               # below this the laptop isn't really playing anything
_window = np.hanning(512).astype(np.float32)
_edges = np.unique(np.geomspace(5, 200, 13).astype(int))  # about 150 Hz to 6000 Hz


def shape(pcm):
    """How loud each of 12 pitches is, every 20 ms. The volume of the whole thing doesn't matter."""
    x = np.frombuffer(pcm, np.int16).astype(np.float32)
    if len(x) < 512:
        return np.zeros((0, len(_edges) - 1), np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(x, 512)[::STEP] * _window
    power = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    bands = np.add.reduceat(power, _edges, axis=1)[:, :-1]
    return np.log(bands + 1e4)


def alike(mic, laptop):
    """From 0 to 1, how much the microphone heard the same thing the laptop played. Both end at about the same moment."""
    a, b = shape(mic), shape(laptop)
    a = a[:-EARLY]  # the newest part may not have reached us from the laptop yet
    n, best = len(a), 0.0
    if n < 25 or len(b) < n:
        return 0.0
    a = a - a.mean(axis=0)
    size = np.sqrt((a * a).sum())
    for late in range(min(EARLY + LATE, len(b) - n + 1)):
        c = b[len(b) - late - n:len(b) - late]
        c = c - c.mean(axis=0)
        best = max(best, float((a * c).sum() / max(size * np.sqrt((c * c).sum()), 1e-6)))
    return best


class Laptop:
    """The laptop's own sound. Everything still works without it, she just gets confused by music more easily."""
    PS = str(WINDOWS / "System32/WindowsPowerShell/v1.0/powershell.exe")

    def __init__(self):
        self.sound, self.lock, self.p = bytearray(), threading.Lock(), None
        self.loud_at, self.low = 0.0, False
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        for _ in range(5):
            began = time.time()
            try:
                path = (HOME / "popup.path").read_text().strip().replace("popup.ps1", "listen.ps1")
                self.p = subprocess.Popen([self.PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path, "-Mix"],
                                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd="/mnt/c")
            except OSError as e:
                print(f"  (can't hear the laptop's own sound: {e})", flush=True)
                return
            if self.low:
                self._tell("LOW")
            while data := self.p.stdout.read(CHUNK * 2):
                self._add(data)
            print(f"  (the laptop's own sound stopped, code {self.p.wait()})", flush=True)
            time.sleep(5 if time.time() - began < 60 else 1)

    def _add(self, data):
        x = np.frombuffer(data[:len(data) // 2 * 2], np.int16).astype(np.float32)
        if x.size and np.sqrt(np.mean(x * x)) > QUIET:
            self.loud_at = time.time()
        with self.lock:
            self.sound += data
            del self.sound[:max(0, len(self.sound) - KEEP * RATE * 2)]

    @property
    def playing(self):
        return time.time() - self.loud_at < 1.5

    def made(self, pcm, same=SAME):
        """True if this microphone sound, which has to be from right now, came out of the laptop."""
        seconds = len(pcm) / 2 / RATE
        if time.time() - self.loud_at > seconds + 1.5:
            return False  # nothing was playing
        with self.lock:
            sound = bytes(self.sound)
        # Compare only the part where something loud happened, not the quiet music before and after you talked
        size = CHUNK * 2
        loud = [float(np.std(np.frombuffer(pcm[i:i + size], np.int16))) for i in range(0, len(pcm) - size + 1, size)]
        busy = [i for i, v in enumerate(loud) if v > 0.3 * max(loud)] or [0]
        after = len(pcm) - (busy[-1] + 1) * size
        pcm, sound = pcm[busy[0] * size:len(pcm) - after], sound[:len(sound) - after]
        match = alike(pcm, sound[-(len(pcm) + (EARLY + LATE + 5) * STEP * 2):])
        if match >= same:
            print(f"  (that was the laptop, not you: {match:.2f})", flush=True)
        return match >= same

    # ---- turning other apps down while you talk ----
    def turn_down(self):
        self.low = True
        self._tell("LOW")

    def turn_up(self):
        if self.low:
            self.low = False
            self._tell("BACK")

    def _tell(self, word):
        try:
            if self.p:
                self.p.stdin.write(word.encode() + b"\n")
                self.p.stdin.flush()
        except (OSError, ValueError):
            pass  # it just closed
