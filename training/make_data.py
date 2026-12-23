"""Makes the training and test data. Run it once, train, then run it again with --mine.

  python make_data.py --voice en_US-libritts_r-medium.onnx --minutes 20
  python train.py
  python make_data.py --voice en_US-libritts_r-medium.onnx --minutes 15 --mine wakeword.npz
  python train.py

The second round plays hours of background sound to the first model and keeps the moments that
fooled it. Training on those is what removed most false alarms.
"""
import argparse
import time
from pathlib import Path

import numpy as np

from features import FRAMES, features, windows
from model import load, predict
from sentences import LOOKALIKES, TALKING, WAKE
from sounds import RATE, Backdrop, Voices, echo, record, to_int16, trim

DATA = Path(__file__).parent / "data"
STEP = 1280  # samples in 80 ms


def around_the_end(sound, end_sample, first, last):
    """The windows that finish close to the moment a phrase ends, counted in 80 ms steps."""
    steps, feats = features(sound)
    distance = steps[FRAMES - 1:] - end_sample // STEP
    return windows(feats)[(distance >= first) & (distance <= last)]


def phrases(voices, backdrop, rng, deadline):
    """Wake phrases and look alikes, half of them with talking or music behind them."""
    yes, no = [], []
    while time.time() < deadline:
        wake = rng.random() < 0.5
        text = str(rng.choice(WAKE if wake else LOOKALIKES + TALKING[:20]))
        voice = trim(voices.say(text, rng.choice(voices.train)))
        for _ in range(3):
            before = rng.uniform(1.6, 2.2)
            if rng.random() < 0.5:
                sound = record(voice, before, 0.6, rng)
            else:
                sound = backdrop.behind(voice, before, 0.6, rng.uniform(1, 16))
            end = int(before * RATE + len(voice))
            if wake:
                yes.append(around_the_end(sound, end, 0, 5))
            else:
                no.append(around_the_end(sound, end, -6, 8))
    return np.concatenate(yes), np.concatenate(no)


def background(backdrop, rng, deadline, model=None):
    """Background sound with no wake phrase. With a model, keep mostly what fools it."""
    kept = []
    while time.time() < deadline:
        x = backdrop.make(RATE * 14) * np.exp(rng.uniform(np.log(0.01), np.log(0.15)))
        if rng.random() < 0.35:
            loud = np.std(x)
            x = echo(x, rng)[:len(x)]
            x *= loud / np.std(x)
        x = x + rng.normal(0, rng.uniform(0.0003, 0.004), len(x))
        w = windows(features(to_int16(x))[1])
        keep = rng.random(len(w)) < (0.06 if model else 0.3)
        if model:
            keep |= predict(model, w) > 0.03
        kept.append(w[keep])
    return np.concatenate(kept)


def held_out(voices, backdrop, rng):
    """Test clips from speakers that are never used in training. Each group is a list of clips."""
    groups = {"quiet": [], "light background": [], "loud background": [], "look alikes": [], "talking": [], "background only": []}
    clip = lambda sound: features(sound)[1]
    for speaker in voices.test:
        wake = trim(voices.say(WAKE[0], speaker))
        groups["quiet"].append(clip(record(wake, 1.6, 1.0, rng)))
        groups["light background"].append(clip(backdrop.behind(wake, 1.6, 0.6, 12)))
        groups["loud background"].append(clip(backdrop.behind(wake, 1.6, 0.6, 5)))
        for text in rng.choice(LOOKALIKES, 3, replace=False):
            groups["look alikes"].append(clip(record(voices.say(str(text), speaker), 1.6, 0.8, rng)))
        for text in rng.choice(TALKING, 3, replace=False):
            groups["talking"].append(clip(record(voices.say(str(text), speaker), 1.6, 0.8, rng)))
    for _ in range(120):
        groups["background only"].append(clip(to_int16(backdrop.make(RATE * 12) * rng.uniform(0.02, 0.12))))
    # Clips have different lengths, so store them end to end with a list of lengths
    return {f"{name}|{part}": value for name, clips in groups.items()
            for part, value in (("x", np.concatenate(clips).astype(np.float16)), ("n", [len(c) for c in clips]))}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--voice", required=True, help="path to Piper's en_US-libritts_r-medium.onnx")
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--mine", help="a trained model to look for mistakes with")
    ap.add_argument("--seed", type=int, default=0, help="use a different one for each copy you run at once")
    args = ap.parse_args()
    DATA.mkdir(exist_ok=True)
    rng = np.random.default_rng([args.seed, bool(args.mine)])
    voices = Voices(args.voice, rng)
    backdrop = Backdrop(voices, TALKING, voices.train, 300 if args.mine else 170, rng)
    start, length = time.time(), args.minutes * 60
    save = lambda name, x: (np.save(DATA / f"{name}_{args.seed}.npy", x.astype(np.float16)), print(name, len(x)))

    if args.mine:
        save("no_mined", background(backdrop, rng, start + length, load(args.mine)))
        return
    yes, no = phrases(voices, backdrop, rng, start + length * 0.7)
    save("yes", yes)
    save("no_phrases", no)
    save("no_background", background(backdrop, rng, start + length))
    if args.seed == 0:
        np.savez(DATA / "test.npz", **held_out(voices, backdrop, rng))
        print("test clips saved")


if __name__ == "__main__":
    main()
