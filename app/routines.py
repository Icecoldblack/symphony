"""One phrase that does several things, like "work mode"."""
import json
import re

from settings import HOME

STARTERS = {
    "work mode": ["open vs code", "open github", "set the volume to 30", "play lofi girl"],
    "study mode": ["set the volume to 20", "play lofi girl", "set a 25 minute timer"],
}
# A new command can only start with one of these. That is how "open Discord and play Drake" is two
# commands, while "open Word and Excel" and "play Salt and Pepper" stay in one piece.
VERBS = (r"open|launch|start|pull up|bring up|go to|play|put on|pause|resume|unpause|stop|skip|next|mute|unmute|"
         r"set|turn|crank|lower|raise|increase|decrease|reduce|volume|google|search|check|tell me|what|lock|cancel")
_BREAK = re.compile(rf"(?:\s*[,;.]\s*(?:and\s+)?(?:then\s+)?|\s+and\s+(?:then\s+|also\s+)?|\s+then\s+)(?=(?:{VERBS})\b)", re.I)


def split_steps(text):
    return [p.strip(" ,.;") for p in _BREAK.split(text) if p.strip(" ,.;")]


def squash(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())  # "Workmode" and "work mode" are the same


class Routines:
    def __init__(self, path=None):
        self.path, self.all = path or HOME / "routines.json", dict(STARTERS)
        try:
            self.all = json.loads(self.path.read_text())
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            print(f"  (could not read the routines, using the starter ones: {e})", flush=True)

    def _save(self):
        new = self.path.with_suffix(".new")
        new.write_text(json.dumps(self.all, indent=1))
        new.replace(self.path)

    def find(self, s):
        """Return the routine's name if that is what was said."""
        s = re.sub(r"^(start|turn on|activate|run|do|begin|go into|go to|switch to|enter|it's|time for|let's do)\s+", "", s)
        s = re.sub(r"^(my|the)\s+|(\s+routine)?(\s+(please|now))?$", "", s)
        return next((name for name in self.all if squash(name) == squash(s)), None)

    def edit(self, s, try_step, taken):
        """Make, list, explain or delete routines. try_step(step) says if she understands a step."""
        m = re.match(rf"when(?:ever)? i say (.+?)[, ]+(?:then )?(?:you (?:should )?|i want you to )?((?:{VERBS})\b.+)", s) \
            or re.match(rf"(?:make|create|add|set up|build) (?:me )?(?:a |an )?(?:new )?routine (?:called |named |for )?(.+?)[,: ]+(?:that |to |which |and |where you )?((?:{VERBS})s?\b.+)", s)
        if m:
            name = m.group(1).strip(" ,.\"'")
            # "that opens Netflix and sets the volume" becomes "open Netflix and set the volume"
            steps = split_steps(re.sub(rf"((?:^|,|\band|\bthen)\s*)({VERBS})s\b", r"\1\2", m.group(2)))
            if len(name.split()) > 5 or taken(name):
                return f"{name.capitalize()} already means something else to me. Pick another name."
            for step in steps:
                if not try_step(step):
                    return f"I didn't get this part: {step}. So I didn't save it. Try wording it another way."
            changed = self.find(name)
            self.all[changed or name] = steps
            self._save()
            return f"{'Updated' if changed else 'Saved'}. Say {name} and I'll {self._spoken(steps)}."
        if re.fullmatch(r"(what|which) (routines|modes) (do i have|do you (have|know)|are there)|(list|tell me) (my |the )?(routines|modes)|what are my (routines|modes)", s):
            return f"You have {', '.join(self.all)}." if self.all else "You don't have any yet."
        m = re.fullmatch(r"what (?:does|is) (?:the )?(.+?)(?: do)?", s)
        if m and (name := self.find(m.group(1))):
            return f"{name.capitalize()}: I {self._spoken(self.all[name])}."
        m = re.fullmatch(r"(?:delete|remove|get rid of|forget) (.+)", s)
        if m and (name := self.find(m.group(1))):
            del self.all[name]
            self._save()
            return f"{name.capitalize()} is gone."
        return None

    @staticmethod
    def _spoken(steps):
        return steps[0] if len(steps) == 1 else ", ".join(steps[:-1]) + " and " + steps[-1]
