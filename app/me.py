"""Asks who is using Symphony. The answers stay in ~/.symphony/me.json on this computer."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))  # find our own files even in Python's safe mode

from settings import HOME


def tidy(text, longest):
    """Keep letters, numbers and simple marks, so an answer can't break a sentence or the prompt."""
    return " ".join(re.sub(r"[^\w\s.,'-]", "", text).split())[:longest]


def ask(question, longest=40):
    print(question, flush=True)
    return tidy(sys.stdin.readline(), longest)


def main():
    print("\nTell Symphony about you. Press Enter to skip a question.")
    name = ask("What should she call you?", 30)
    sounds = ask(f"How do you say {name}? Write it how it sounds, or press Enter if it's said the way it's spelled:") if name else ""
    city = ask("What city are you in, for the weather? For example: Chicago, Illinois", 60)
    HOME.mkdir(exist_ok=True)
    (HOME / "me.json").write_text(json.dumps({"name": name, "sounds_like": sounds, "city": city}))
    print(f"Saved. She'll {'call you ' + name if name else 'keep it simple and not use a name'}.")


if __name__ == "__main__":
    main()
