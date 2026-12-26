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
    """Records all the time in the background and hands out 80 ms pieces.

    Right after Windows starts, or after sleep, the microphone can be missing, frozen, or connected
    but sending nothing but zeros. Then she connects again instead of listening to nothing forever.
    """
    ZEROS = 6.0   # seconds of pure zeros before reconnecting, if it never sent real sound
    QUIET = 120.0  # the same once it did work, because noise removal can make a quiet room pure zeros
    FROZEN = 5.0  # seconds without any data at all before reconnecting

    def __init__(self):
        self.q: queue.Queue[bytes] = queue.Queue(maxsize=400)  # about 32 seconds
        self.p, self.frozen, self.worked, self.last_sound = None, False, False, time.time()
        self.connected = time.time()  # when the last connection was made
        self.also = None  # gets every piece of sound too, for meeting notes
        threading.Thread(target=self._run, daemon=True).start()

    @property
    def trouble(self):
        """True if she really can't hear, and it isn't just a quiet room."""
        return time.time() - self.last_sound > 45 and (self.frozen or not self.worked)

    @staticmethod
    def _source():
        """Find the real microphone. Sources named "monitor" only repeat what the speakers play."""
        try:
            out = subprocess.run(["pactl", "list", "short", "sources"], capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.TimeoutExpired):
            return None
        names = [line.split("\t")[1] for line in out.splitlines() if "\t" in line]
        return next((n for n in names if not n.endswith(".monitor")), None)

    def _run(self):
        size = CHUNK * 2  # two bytes per sample
        patience, said = self.ZEROS, ""

        def note(text):
            nonlocal said
            if text != said:
                print(f"  ({text})", flush=True)
                said = text

        while True:
            source = self._source()
            if not source:
                note("waiting for the microphone")
                time.sleep(2)
                continue
            self.p = subprocess.Popen(
                ["parec", f"--device={source}", "--format=s16le", f"--rate={RATE}", "--channels=1", "--latency-msec=80"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            self.connected = time.time()
            zeros, last = 0, time.time()
            while len(data := self.p.stdout.read(size)) == size:
                now = time.time()
                if now - last > 20:  # the laptop was asleep, and old connections often stay silent after that
                    note("the laptop was asleep, connecting again")
                    self.p.kill()
                    break
                last = now
                if data.count(0) == size:
                    zeros += 1
                    if zeros * SECONDS_PER_CHUNK > (self.QUIET if self.worked else patience):
                        note("the microphone is only sending silence, connecting again")
                        patience = min(patience * 1.5, 30)  # it may just be muted, so slow down
                        self.p.kill()
                        break
                else:
                    zeros, patience, self.last_sound, self.worked = 0, self.ZEROS, now, True
                    note("the microphone is working")
                if self.also:
                    self.also(data)
                try:
                    self.q.put_nowait(data)
                except queue.Full:
                    self.flush()  # nobody was reading, so the old sound is useless
            if self.p.poll() is None:
                self.p.kill()
            elif not self.worked:
                time.sleep(1)  # it would not even start, so do not hurry
            self.p.wait()
            time.sleep(0.1)

    def read(self) -> bytes:
        """The next piece of sound, or plain silence while the microphone is gone."""
        try:
            data = self.q.get(timeout=SECONDS_PER_CHUNK if self.frozen else self.FROZEN)
            self.frozen = False
            return data
        except queue.Empty:
            self.frozen = True
            if time.time() - self.connected > self.FROZEN and self.p and self.p.poll() is None:
                self.connected = time.time()
                self.p.kill()  # connected but frozen, so _run will connect again
            return bytes(CHUNK * 2)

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
    about a second of quiet, or after 30 seconds. The room can change while you talk, for example when
    music starts, so the quietest moments of the last three seconds keep raising or lowering the bar.
    """
    level = lowest = min(max(250.0, room_noise * 2.5), 2500.0)
    frames, loud, quiet, started, volumes = [], 0, 0, False, []
    for i in range(int(30 / SECONDS_PER_CHUNK)):
        c = mic.read()
        frames.append(c)
        volume = loudness(c)
        volumes = volumes[-36:] + [volume]
        if len(volumes) >= 12:
            level = min(max(lowest, float(np.percentile(volumes, 10)) * 1.8), 4000.0)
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
