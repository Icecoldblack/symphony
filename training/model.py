"""Loading, saving and running the small network, in the same file format the app uses."""
import numpy as np


def forward(x, layers):
    for i, (w, b) in enumerate(layers):
        x = x @ w + b
        if i < len(layers) - 1:
            x = np.maximum(x, 0)  # ReLU
    return 1 / (1 + np.exp(-np.clip(x[:, 0], -30, 30)))


def normalize(windows, mean, std):
    return ((windows - mean) / std).reshape(len(windows), -1).astype(np.float32)


def predict(model, windows):
    layers, mean, std = model[:3]
    return forward(normalize(windows, mean, std), layers) if len(windows) else np.zeros(0)


def save(path, layers, mean, std, limit, need):
    """Weights become whole numbers from -127 to 127, which makes the file four times smaller."""
    out = {"n": len(layers), "mean": mean.astype(np.float32), "std": std.astype(np.float32), "limit": limit, "need": need}
    for i, (w, b) in enumerate(layers):
        scale = np.abs(w).max(0) / 127 + 1e-12
        out[f"w{i}"], out[f"s{i}"], out[f"b{i}"] = np.round(w / scale).astype(np.int8), scale.astype(np.float32), b
    np.savez_compressed(path, **out)


def load(path):
    """Returns (layers, mean, std, limit, need)."""
    d = np.load(path)
    layers = [(d[f"w{i}"].astype(np.float32) * d[f"s{i}"], d[f"b{i}"]) for i in range(int(d["n"]))]
    return layers, d["mean"], d["std"], float(d["limit"]), int(d["need"])
