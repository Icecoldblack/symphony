"""Tests a model on speakers it never heard in training.

  python evaluate.py ../app/wakeword.npz
"""
import sys
from pathlib import Path

import numpy as np

from features import windows
from model import load, predict


def heard(scores, limit, need):
    """True if the score stays over the limit for enough steps in a row."""
    streak = 0
    for s in scores:
        streak = streak + 1 if s > limit else 0
        if streak >= need:
            return True
    return False


def main():
    model = load(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "wakeword.npz")
    limit, need = model[3:]
    test = np.load(Path(__file__).parent / "data/test.npz")
    print(f"limit {limit}, needs {need} in a row")
    for name in dict.fromkeys(k.split("|")[0] for k in test):
        ends = np.cumsum(test[f"{name}|n"])
        clips = np.split(test[f"{name}|x"].astype(np.float32), ends[:-1])
        hits = sum(heard(predict(model, windows(c)), limit, need) for c in clips)
        goal = "should hear" if "background" in name and "only" not in name or name == "quiet" else "should ignore"
        print(f"  {name:18} woke up {hits:3} of {len(clips)} ({hits / len(clips):.0%}), {goal}")


if __name__ == "__main__":
    main()
