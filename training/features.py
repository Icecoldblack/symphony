"""Turns sound into the numbers the wake word model looks at.

openWakeWord provides two ready made networks: one makes a spectrogram, the other squeezes it into
96 numbers every 80 ms. Here they run over a whole clip at once, which is much faster than streaming.
"""
import urllib.request
from pathlib import Path

import numpy as np
import onnxruntime as ort

CACHE = Path(__file__).parent / "cache"
SOURCE = "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/"
FRAMES = 16  # the model looks at 16 steps, about 1.3 seconds


def _session(name):
    CACHE.mkdir(exist_ok=True)
    path = CACHE / name
    if not path.exists():
        urllib.request.urlretrieve(SOURCE + name, path)
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    return ort.InferenceSession(str(path), options)


_mel = _embed = None


def features(sound):
    """16 kHz int16 sound in. Returns (step numbers, features), where one step is 80 ms of sound."""
    global _mel, _embed
    if _mel is None:
        _mel, _embed = _session("melspectrogram.onnx"), _session("embedding_model.onnx")
    whole = len(sound) // 1280 * 1280
    mel = _mel.run(None, {_mel.get_inputs()[0].name: sound[:whole].astype(np.float32)[None]})[0].squeeze() / 10 + 2
    ends = range(76, len(mel) + 1, 8)
    pieces = np.stack([mel[e - 76:e] for e in ends])[..., None].astype(np.float32)
    name = _embed.get_inputs()[0].name
    out = np.concatenate([_embed.run(None, {name: pieces[i:i + 32]})[0].reshape(-1, 96)
                          for i in range(0, len(pieces), 32)])
    # One spectrogram row is 160 samples. This lines the steps up with the live, streaming version.
    return np.array([int(np.ceil((e * 160 + 240) / 1280)) for e in ends]), out


def windows(feats):
    """Every run of 16 steps in a clip, shape (n, 16, 96)."""
    if len(feats) < FRAMES:
        return np.zeros((0, FRAMES, 96), np.float32)
    return np.lib.stride_tricks.sliding_window_view(feats, FRAMES, axis=0).transpose(0, 2, 1)
