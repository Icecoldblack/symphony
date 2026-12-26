"""Works out what you mean when you ask for music or volume in your own words.

There is no AI in here, so it takes no time. It looks at which words are there, in any order. To keep
it from guessing wrong, every word has to be one that fits, so "turn it up" is about the volume but
"turn up the heat" and "what is the volume of a cube" are not.
"""
import re

TENS = {"ten": 10, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100}
SMALL = {w: n for n, w in enumerate("zero one two three four five six seven eight nine".split())}

EXTRA = set("a an the my this that that's it its it's is so too way very please just can could you would will i i'd we me us for now right again to at by of on and be s more some thanks "
            "hey yo ok okay percent".split())
SOUND = {"volume", "sound", "audio", "loudness"}
PLAYING = {"it", "that", "this", "music", "song", "songs", "track", "tunes", "spotify", "video", "youtube", "laptop", "computer", "speaker", "speakers"}
UP = {"up", "increase", "raise", "boost", "bump", "louder", "higher", "crank", "blast"}
DOWN = {"down", "decrease", "lower", "reduce", "drop", "quieter", "softer"}
MOVE = {"turn", "put", "make", "set", "bring", "change", "adjust", "get", "move", "crank", "bump", "blast", "pump", "take", "want", "need"}
LITTLE, LOTS = {"bit", "little", "tiny", "slightly", "touch", "notch"}, {"lot", "much", "really"}
MOST = {"max", "maximum", "full", "maxed"}
LEAST = {"min", "minimum"}
CANT_HEAR = {"can't", "cant", "cannot", "barely", "hardly", "hear", "you"}


def _number(words):
    """The number in "to 50", "to fifty" or "to twenty five"."""
    total = None
    for w in words:
        n = int(w) if w.isdigit() else TENS.get(w, SMALL.get(w))
        if n is not None:
            total = n if total is None else total + n
    return total


def volume(s):
    """Returns ("set", percent), ("up", percent), ("down", percent), ("mute",) or None if it isn't about the volume."""
    s = s.lower().replace("\u2019", "'").replace("%", " percent")
    words = re.findall(r"[a-z']+|\d+", s)
    have = set(words)
    if not words or len(words) > 14 or words[0] in ("is", "are", "do", "does", "did", "why", "how", "what", "who", "when", "where") or re.search(r"\bvolume of\b", s):
        return None
    if re.fullmatch(r"(?:please )?(?:(?:un)?mute|silence|quiet)(?: (?:it|that|the|my|this|sound|music|audio|volume|song|video|laptop|computer|spotify|everything|please))*", s.strip(" .?!")) \
            or ({"off"} & have and SOUND & have and have <= EXTRA | SOUND | {"turn", "shut", "off", "all"}):
        return ("mute",) if have != {"quiet"} else ("down", 10)
    number = _number(words)
    numbers = {w for w in words if w.isdigit() or w in TENS or w in SMALL}
    known = EXTRA | SOUND | PLAYING | UP | DOWN | MOVE | LITTLE | LOTS | MOST | LEAST | CANT_HEAR | numbers | {"loud", "quiet", "low", "high", "soft", "all", "half", "halfway", "level", "go"}
    if not have <= known:
        return None

    named = bool(SOUND & have)
    if "hear" in have:  # "I can't hear it", "I can barely hear you"
        return ("up", 10) if have & {"can't", "cant", "cannot", "barely", "hardly"} else None
    if {"too", "so", "way", "very"} & have and not MOVE & have:  # "it's too loud"
        if {"loud", "high"} & have and (named or "loud" in have):
            return ("down", 10)
        if {"quiet", "low", "soft"} & have and (named or "quiet" in have):
            return ("up", 10)
    # Without the word volume, only things people say about sound count: "turn it up", "make it louder", "lower the music"
    turned = {"up", "down"} & have and {"turn", "crank", "bring", "bump", "pump"} & have and PLAYING & have
    if not (named or turned or {"louder", "quieter", "softer", "crank", "blast"} & have or (DOWN | UP) & have and {"music", "song"} & have
            or number is not None and "music" in have or have in ({"lower", "it"}, {"raise", "it"}) or ({"loud", "quiet"} & have and "make" in have)):
        return None

    up, down = bool(UP & have or {"loud"} & have), bool(DOWN & have or {"quiet", "soft"} & have)
    if MOST & have or ("all" in have and "way" in have and up and not down):
        return ("set", 100)
    if LEAST & have or ("all" in have and "way" in have and down):
        return ("set", 0)
    if "half" in have or "halfway" in have:
        return ("set", 50)
    if number is not None:
        if re.search(r"\bby\b", s) and (up or down):
            return ("up" if up and not down else "down", min(100, number))
        # In "increase the volume 20" there is no "to", but a number on its own still means where to put it
        return ("set", min(100, number))
    if up == down:
        return None
    return ("up" if up else "down", 4 if LITTLE & have else 24 if LOTS & have else 10)


# ---- music ----
MUSIC = {"music", "song", "songs", "tunes", "tune", "track", "tracks", "spotify"}
ANYTHING = {"something", "anything", "whatever", "stuff"}
START = {"play", "put", "start", "throw", "resume", "continue", "unpause", "shuffle", "blast", "hit", "bump", "playing", "turn", "need", "want", "wanna", "gimme", "give", "get", "let's", "lets"}
MUSIC_EXTRA = EXTRA | set("i'm like love feel hear listen listening have with us any good nice random back up gotta got going want wanna let need go ahead keep little bit no matter you".split())


def wants_music(s):
    """True for "play some music", "put something on" or just "music", when no song or artist is named."""
    words = re.findall(r"[a-z']+|\d+", s.lower().replace("\u2019", "'"))
    have = set(words)
    if not words or not have <= MUSIC | ANYTHING | START | MUSIC_EXTRA or have & {"off", "no"}:
        return False
    if not MUSIC & have:  # "play something" is music, "give me something" is not
        return bool(ANYTHING & have) and ("play" in have or {"put", "on"} <= have or {"throw", "on"} <= have)
    if have <= MUSIC - {"spotify", "song", "track", "tune"} | {"please", "some", "now"}:
        return True  # just "music please"
    if {"hear", "listen", "listening"} & have:
        return bool(have & {"want", "wanna", "let's", "lets", "let", "like", "can", "gotta", "need", "could", "feel"}) and not have & {"you"}
    if "turn" in have:
        return "on" in have or "back" in have
    return bool(START & have) and not ({"i", "love"} <= have or {"i", "like"} <= have)


STOP_MUSIC = re.compile(r"(?:(?:turn|shut|cut|switch) (?:the |my |this |that )?(?:music|song|spotify|it) off|(?:turn|shut|cut|switch) off (?:the |my |this |that )?(?:music|song|spotify)|"
                        r"(?:cut|kill|end|quit|stop|pause) (?:the |my |this |that |playing )*(?:music|song|songs|spotify|tunes)|no more (?:music|songs)|(?:stop|pause) (?:spotify|playing)(?: (?:music|songs|spotify))?)")
NEXT_SONG = re.compile(r"(?:(?:go|skip|move) (?:on )?to (?:the )?next(?: (?:song|track|one))?|(?:play |put on )?(?:the )?next (?:song|track|one)|(?:change|switch|skip) (?:the |this |that )?(?:song|track|music|one)|"
                       r"(?:play|put on) (?:something else|(?:a |some )?(?:different|another|other) (?:song|songs|track|music|one))|(?:a )?different song|i (?:don't|do not) (?:like|want) this (?:song|one)|(?:i )?hate this song)")
# "Put some Drake on", "I want to hear Drake"
WANTED = re.compile(r"(?:(?:put|throw|turn) (?:on )?some (?P<a>.+?)(?: on)?|(?:put|throw) on (?P<b>.+)|(?:i want to|i wanna|i'd like to|i would like to|let me|let's|can i|can we|i need to|i feel like) "
                    r"(?:hear|listen to|listening to) (?:some |the song )?(?P<c>.+))")
NOT_MUSIC = re.compile(r"\b(?:jokes?|story|stories|you|your|about|what|how|why|news|weather|calendar|schedule|speech|podcast|effort|clothes|shoes|lights?|coffee|water|weight|book|opinion|thoughts?|more|it|this|that|them)\b")


def wanted_song(s):
    """The song or artist in "put some Drake on", or None."""
    m = WANTED.fullmatch(s)
    name = m and (m.group("a") or m.group("b") or m.group("c"))
    return name if name and not NOT_MUSIC.search(name) and len(name.split()) <= 9 else None
