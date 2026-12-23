"""Trains the wake word network. It is written in plain NumPy, including the backward pass and Adam.

  python train.py              uses everything in data/ and writes wakeword.npz
  python train.py --steps 500  a quick try
"""
import argparse
from pathlib import Path

import numpy as np

from model import forward, normalize, save

HERE = Path(__file__).parent
SIZES = (16 * 96, 96, 32, 1)
BATCH = 512
DROPOUT = 0.25


def read(pattern):
    files = sorted((HERE / "data").glob(pattern))
    return np.concatenate([np.load(f) for f in files]).astype(np.float32) if files else np.zeros((0, 16, 96), np.float32)


def hardest(x, layers, share):
    """The examples the network is most wrong about right now."""
    scores = np.concatenate([forward(x[i:i + 20000], layers) for i in range(0, len(x), 20000)])
    return x[np.argsort(-scores)[:max(1, int(len(x) * share))]]


def fit(yes, phrases, background, steps, seed=0):
    rng = np.random.default_rng(seed)
    layers = [[rng.normal(0, (2 / a) ** 0.5, (a, b)).astype(np.float32), np.zeros(b, np.float32)]
              for a, b in zip(SIZES, SIZES[1:])]
    m = [[np.zeros_like(p) for p in layer] for layer in layers]  # Adam's running averages
    v = [[np.zeros_like(p) for p in layer] for layer in layers]
    hard_phrases, hard_background = phrases, background
    pick = lambda x, n: x[rng.integers(len(x), size=n)]

    for t in range(1, steps + 1):
        if t % max(1, steps // 6) == 0 and t < steps:  # look harder at what still fools it
            hard_phrases, hard_background = hardest(phrases, layers, 0.2), hardest(background, layers, 0.1)
        x = np.concatenate([pick(yes, BATCH // 2), pick(phrases, BATCH // 2), pick(hard_phrases, BATCH // 4),
                            pick(background, BATCH // 2), pick(hard_background, BATCH // 2)])
        y = np.zeros(len(x), np.float32)
        y[:BATCH // 2] = 1
        x = x + rng.normal(0, 0.15, x.shape).astype(np.float32)

        # Forward, remembering each layer's output
        outs = [x]
        for i, (w, b) in enumerate(layers):
            z = outs[-1] @ w + b
            if i < len(layers) - 1:
                z = np.maximum(z, 0) * ((rng.random(z.shape) > DROPOUT) / (1 - DROPOUT))
            outs.append(z.astype(np.float32))

        # Backward. False alarms are more annoying than misses, so they count 1.5 times as much.
        p = 1 / (1 + np.exp(-np.clip(outs[-1][:, 0], -30, 30)))
        grad = ((p - (y * 0.98 + 0.01)) * np.where(y == 1, 1.0, 1.5) / len(y))[:, None].astype(np.float32)
        rate = 1e-3 * min(1, t / 200) * (0.5 * (1 + np.cos(np.pi * t / steps)) + 0.01)
        for i in reversed(range(len(layers))):
            grads = (outs[i].T @ grad, grad.sum(0))
            if i:
                grad = (grad @ layers[i][0].T) * (outs[i] > 0) / (1 - DROPOUT)
            layers[i][0] *= 1 - rate * 0.02  # weight decay
            for j, g in enumerate(grads):
                m[i][j] = 0.9 * m[i][j] + 0.1 * g
                v[i][j] = 0.999 * v[i][j] + 0.001 * g * g
                layers[i][j] -= (rate * (m[i][j] / (1 - 0.9 ** t)) / (np.sqrt(v[i][j] / (1 - 0.999 ** t)) + 1e-8)).astype(np.float32)
    return layers


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", type=int, default=9000)
    ap.add_argument("--out", default=str(HERE / "wakeword.npz"))
    args = ap.parse_args()
    yes, phrases = read("yes_*.npy"), read("no_phrases_*.npy")
    background = np.concatenate([read("no_background_*.npy"), read("no_mined_*.npy")])
    print(f"{len(yes)} wake windows, {len(phrases)} look alike windows, {len(background)} background windows")
    sample = np.concatenate([yes[::7].reshape(-1, 96), background[::17].reshape(-1, 96)])
    mean, std = sample.mean(0), sample.std(0) + 1e-3
    layers = fit(*(normalize(x, mean, std) for x in (yes, phrases, background)), args.steps)
    save(args.out, layers, mean, std, limit=0.2, need=2)
    print("saved", args.out)


if __name__ == "__main__":
    main()
