"""Listens for "Hey Symphony" with a small model trained just for that phrase.

It works in two steps. A ready made model from openWakeWord turns sound into 96 numbers every 80 ms.
Our own small neural network looks at the last 16 of those (about 1.3 seconds) and says how much it
sounds like the wake phrase. The network is plain NumPy, so nothing else is needed to run it.
See the training folder for how it was made.
"""
import collections
from pathlib import Path

import numpy as np
from pyopen_wakeword import OpenWakeWordFeatures


class Wake:
    """Feed it 80 ms pieces of sound. heard() is True once each time the phrase is said."""

    def __init__(self, extra=0.0):
        d = np.load(Path(__file__).parent / "wakeword.npz")
        # The weights are stored as small whole numbers to save space, so scale them back up
        self.layers = [(d[f"w{i}"].astype(np.float32) * d[f"s{i}"], d[f"b{i}"]) for i in range(int(d["n"]))]
        self.mean, self.std = d["mean"], d["std"]
        self.limit, self.need = float(d["limit"]) + extra, int(d["need"])
        self.features = OpenWakeWordFeatures.from_builtin()
        self.reset()

    def reset(self):
        self.features.reset()
        self.frames = collections.deque(maxlen=16)
        self.streak, self.last = 0, 0.0

    def score(self):
        x = ((np.concatenate(self.frames) - self.mean) / self.std).reshape(-1)
        for i, (w, b) in enumerate(self.layers):
            x = x @ w + b
            if i < len(self.layers) - 1:
                x = np.maximum(x, 0)  # ReLU
        return float(1 / (1 + np.exp(-np.clip(x[0], -30, 30))))

    def heard(self, chunk: bytes) -> bool:
        hit = False
        for e in self.features.process_streaming(chunk):
            for row in np.asarray(e, np.float32).reshape(-1, 96):
                self.frames.append(row[None])
                if len(self.frames) == 16:
                    self.last = self.score()
                    # It has to be sure a few times in a row, which removes most false alarms
                    self.streak = self.streak + 1 if self.last > self.limit else 0
                    hit = hit or self.streak >= self.need
        return hit
