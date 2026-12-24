"""Things you ask Symphony to remember. They stay in one small file on this laptop.

Only what you ask her to keep is saved, never whole conversations.
"""
import datetime
import json
import os
import re
import time

from settings import HOME

MOST = 40          # how many facts she keeps
LONGEST = 200      # letters in one fact
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
PRIVATE = re.compile(r"\b(password|passcode|pin (number|code)|my pin|social security|(credit|debit) card|bank account|routing number)\b", re.I)
SMALL_WORDS = set("a an the my your our his her their i im me you we it is are was were be am do does did what whats when where "
                  "who whos how why which that this about of on in at to for and or with have has had will can tell know "
                  "remember forget s t".split())
SWAP = {"i": "you", "me": "you", "my": "your", "mine": "yours", "myself": "yourself", "i'm": "you're", "i've": "you've",
        "i'll": "you'll", "i'd": "you'd"}


def words(text):
    """The words that carry meaning, with simple plurals removed: "my exams" and "exam" match."""
    found = re.findall(r"[a-z0-9]+", text.lower().replace("'s", ""))
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found if w not in SMALL_WORDS}


def to_you(text):
    """Turn "my exam" into "your exam", so she can say it back."""
    text = re.sub(r"\bi (was|am)\b", lambda m: "you " + ("were" if m.group(1).lower() == "was" else "are"), text, flags=re.I)
    return re.sub(r"[A-Za-z']+", lambda m: SWAP.get(m.group().lower(), m.group()), text)


def with_dates(text, today=None):
    """Add the real date after words like "tomorrow", because they mean nothing a week later."""
    today = today or datetime.date.today()

    def dated(m):
        word = m.group(1).lower()
        if word in DAYS:
            ahead = (DAYS.index(word) - today.weekday()) % 7 or 7
        else:
            ahead = 1 if word == "tomorrow" else 0
        day = today + datetime.timedelta(ahead)
        return f"{m.group(0)} ({day.strftime('%B %-d') if word in DAYS else day.strftime('%A, %B %-d')})"

    text = re.sub(r"\b(today|tonight|tomorrow)\b", dated, text, flags=re.I)
    # "every Friday" and "on Fridays" repeat, and "next Friday" is unclear, so leave those alone
    return re.sub(r"(?<!every )(?<!next )(?<!last )(?<!each )\b(" + "|".join(DAYS) + r")\b(?! \(|,? (?:the )?\d|,? (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec))", dated, text, count=1, flags=re.I)


class Memory:
    def __init__(self, path=None):
        self.path, self.facts, self.saved_at, self.asked_to_clear = path or HOME / "memory.json", [], 0.0, 0.0
        try:
            self.facts = json.loads(self.path.read_text())
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            print(f"  (could not read her memory: {e})", flush=True)

    def _save(self):
        new = self.path.with_suffix(".new")  # write a copy first, so a crash cannot leave half a file
        with open(os.open(new, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w") as f:
            json.dump(self.facts, f, indent=1)
        new.replace(self.path)

    def for_model(self, question):
        """The saved facts that share a word with the question, as text for the language model."""
        asked = words(question)
        found = [f for f in self.facts if asked & words(f["text"])][-6:]
        return "\n".join(f"- {f['text']} (told you on {f['day']})" for f in found)

    def knows(self, question):
        """True if a question about "my" something is about a saved fact."""
        if not re.search(r"\b(my|i|i'm|me|mine)\b", question.lower()):
            return False
        asked = words(question)
        return any(asked & words(f["text"]) for f in self.facts)

    def _matching(self, topic):
        asked = words(topic)
        scored = [(len(asked & words(f["text"])) / max(len(asked), 1), i) for i, f in enumerate(self.facts)]
        best = max(scored, default=(0, 0))[0]
        return [self.facts[i] for score, i in scored if score == best and score >= 0.5]

    # ---- what you can say ----
    def handle(self, s, said):
        """s is the cleaned up lowercase text, said is what you really said."""
        s = re.sub(r"[?.!]+$", "", s)
        if self.asked_to_clear and time.time() - self.asked_to_clear < 30:
            self.asked_to_clear = 0
            if re.match(r"(yes|yeah|yep|sure|do it|go ahead)\b", s):
                self.facts = []
                self._save()
                return "Okay. Clean slate. I remember nothing."
        for look in (self._remember, self._recall, self._forget):
            reply = look(s, said)
            if reply:
                return reply
        return None

    def _remember(self, s, said):
        start = (r"(?:remember|don'?t forget|do not forget|keep in mind|make a note|take a note|note|write down)"
                 r"(?: of)?(?: that| this| the fact that)?")
        s, said = (re.sub(r"^note to self[ ,:]*", "remember ", x, flags=re.I) for x in (s, said))
        if re.fullmatch(start, s) and s != "note":
            return "Remember what? Say it all in one go, like: remember my locker is 212."
        m = re.search(r"\b" + start + r"[ ,:]+(.+)$", said, re.I | re.S)
        if not m or not re.match(start + r"\b", s) or said.strip().endswith("?"):
            return None
        if re.match(r"(remember|note) (when|how|what|who|why|where|the time|me|it|him|her|them)\b", s):
            return None  # "Remember when we..." is chatting, not something to save
        fact = " ".join(m.group(1).split()).strip(" .,!")
        return self.add(fact)

    def add(self, fact):
        if PRIVATE.search(fact):
            return "I'm not saving that one. My memory is a plain file, so keep passwords and card numbers in a password manager."
        if len(fact) > LONGEST:
            return "That's a lot. Give me the short version and I'll remember it."
        if len(self.facts) >= MOST:
            return f"My memory is full at {MOST} things. Tell me something to forget first."
        text = with_dates(fact)
        if any(f["text"].lower() == text.lower() for f in self.facts):
            return "Already got that one."
        self.facts.append({"text": text, "day": datetime.date.today().strftime("%A, %B %-d, %Y")})
        self._save()
        self.saved_at = time.time()
        if re.match(r"to\s", fact, re.I):
            return f"Got it. I'll remember {to_you(fact)}, but you have to ask me about it. I won't bring it up on my own."
        return f"Got it. {to_you(fact)[:1].upper()}{to_you(fact)[1:]}."

    def _recall(self, s, said):
        everything = (r"what (do|did|can|have) (you|i) (remember|know|tell you|told you)( to remember)?( about (me|myself))?( so far)?|"
                      r"what('s| is) in your memory|what do you have saved|read (me )?your memory")
        if re.fullmatch(everything, s):
            if not self.facts:
                return "Nothing yet. Say remember, and then whatever you want me to keep."
            latest = [to_you(f["text"]) for f in self.facts[-5:]]
            count = f"I remember {len(self.facts)} things. The latest: " if len(self.facts) > 5 else "Here's what I've got: "
            return count + "; ".join(latest) + "."
        m = re.fullmatch(r"what do you (?:remember|know) about (my .+|.+)", s)
        found = self._matching(m.group(1)) if m else []
        return "You told me: " + "; ".join(to_you(f["text"]) for f in found[:3]) + "." if found else None

    def _forget(self, s, said):
        if re.fullmatch(r"(forget|erase|delete|clear|wipe) (everything|it all|all of it|your memory|all your memory|everything you (know|remember).*)", s):
            if not self.facts:
                return "There's nothing to forget."
            self.asked_to_clear = time.time()
            return f"That wipes all {len(self.facts)} things I remember. Say yes if you're sure."
        if re.fullmatch(r"forget (that|this|it|about it|about that|the last (one|thing))", s):
            if self.facts and time.time() - self.saved_at < 120:  # otherwise it just means "never mind"
                return self._drop(self.facts[-1])
            return None
        m = re.match(r"(?:forget|stop remembering)(?: about| that| the part about| the thing about)? (.+)", s)
        if not m:
            return None
        found = self._matching(m.group(1))
        if len(found) > 1:
            return "I have a few like that: " + "; ".join(to_you(f["text"]) for f in found[:3]) + ". Which one?"
        return self._drop(found[0]) if found else f"I don't have anything saved about {to_you(m.group(1))}."

    def _drop(self, fact):
        self.facts.remove(fact)
        self._save()
        self.saved_at = 0.0
        return f"Forgotten: {to_you(fact['text'])}."
