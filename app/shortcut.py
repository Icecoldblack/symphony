"""The keyboard shortcut that wakes her up without saying her name.

The island asks Windows for this one combination and tells us when it is pressed. Windows never
tells it about anything else you type.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))  # find our own files even in Python's safe mode

from settings import HOME, SHORTCUT

SAVED = HOME / "shortcut.txt"
# Windows adds these numbers together to know which keys have to be held down
HOLD = {"ctrl": (2, "Ctrl"), "control": (2, "Ctrl"), "alt": (1, "Alt"), "shift": (4, "Shift"), "win": (8, "Win"), "windows": (8, "Win")}


# What setup offers. "~" is what you get by really pressing Shift and `, so that works too.
CHOICES = {"1": "shift+`", "2": "alt+`", "3": "ctrl+alt+y", "4": "off", "~": "shift+`"}


def read_keys(text):
    """Turn "ctrl+alt+y" into (3, 89, "Ctrl + Alt + Y"), which is what Windows needs. None if it can't be used."""
    parts = [p for p in re.split(r"[\s+]+", text.lower()) if p and p != "and"]
    if not parts:
        return None
    *held, key = parts
    if any(h not in HOLD for h in held):
        return None
    held = dict(HOLD[h] for h in held)  # the same key twice only counts once
    backtick = key in ("`", "~", "backtick", "tilde")  # the key above Tab
    # With only one key held, it could take over things like Ctrl + C in every app. The key above Tab
    # is rarely used, so one is enough there.
    if len(held) < (1 if backtick else 2):
        return None
    if backtick:
        code, key = 192, "`"
    elif re.fullmatch(r"[a-z0-9]", key):
        code = ord(key.upper())
    elif key == "space":
        code = 32
    elif re.fullmatch(r"f([1-9]|1[01])", key):  # Windows keeps F12 for itself
        code = 111 + int(key[1:])
    else:
        return None
    names = [name for number, name in ((2, "Ctrl"), (8, "Win"), (1, "Alt"), (4, "Shift")) if number in held]
    return sum(held), code, " + ".join(names + [key.title()])


def load():
    """The shortcut to use, or None if it was turned off."""
    try:
        text = SAVED.read_text().strip()
    except (OSError, ValueError):
        text = SHORTCUT
    return None if text == "off" else read_keys(text) or read_keys(SHORTCUT)


def main():
    """Setup runs this to change it."""
    now = load()
    print(f"\nYour shortcut is {now[2] if now else 'off'}. Press it and talk, without saying her name.")
    print("  1 = Shift + `   (the key above Tab)")
    print("  2 = Alt + `")
    print("  3 = Ctrl + Alt + Y")
    print("  4 = no shortcut")
    while True:
        print("Type a number and press Enter. For other keys, type their names, like ctrl+alt+j. Or just press Enter to keep it:", flush=True)
        text = sys.stdin.readline().strip().lower()
        text = CHOICES.get(text, text)
        if not text:
            print("Kept how it was.")
            return
        keys = read_keys(text)
        if keys or text == "off":
            HOME.mkdir(exist_ok=True)
            SAVED.write_text(text)
            if keys and keys[:2] == (4, 192):
                print("Heads up: this is how you type ~, so you can't type that in any app while she is on.")
            print(f"Saved. {'Press ' + keys[2] + ' to talk to her.' if keys else 'The shortcut is off.'}")
            return
        print("That one won't work. Hold at least two of Ctrl, Alt, Shift and Win, plus a letter, a number, Space or F1 to F11.")
        print("With ` (the key above Tab), holding one is enough.")


if __name__ == "__main__":
    main()
