"""The language model. It runs locally in Ollama and we reach it through OpenJarvis."""
import asyncio
import datetime
import re
import sys

from phrases import SYSTEM, THEM
from settings import MAX_ANSWER_TOKENS, MEMORY


class Brain:
    def __init__(self, memory=None):
        from openjarvis.core.config import load_config
        from openjarvis.core.types import Message, Role
        from openjarvis.engine import get_engine
        from openjarvis.security import setup_security
        self.Message, self.Role = Message, Role
        config = load_config()
        found = get_engine(config, "ollama")  # asking for Ollama by name means it never falls back to the cloud
        if not found:
            sys.exit("Ollama is not running, so Symphony has no brain. Close this and try again.")
        self.engine = setup_security(config, found[1]).engine
        self.model = config.intelligence.default_model or "qwen3.5:4b"
        self.loop = asyncio.new_event_loop()
        self.memory, self.history = memory, []

    async def _sentences(self, emit, max_tokens, known=""):
        """Stream an answer and hand over each sentence as soon as it is finished.

        This lets her start talking before the whole answer exists.
        """
        today = datetime.date.today().strftime(" Today is %A, %B %-d, %Y.")
        messages = [self.Message(role=self.Role.SYSTEM, content=SYSTEM + today + known), *self.history[-MEMORY:]]
        full = pending = ""
        async for token in self.engine.stream(messages, model=self.model, temperature=0.75,
                                              max_tokens=max_tokens, num_ctx=8192):
            full += token
            pending += token
            while m := re.search(r"[.!?]+\s+", pending):
                emit(pending[:m.end()].strip())
                pending = pending[m.end():]
        if pending.strip():
            emit(pending.strip())
        return full

    def write(self, instructions, text, max_tokens):
        """Written work, like a meeting summary. Not part of any chat."""
        async def run():
            messages = [self.Message(role=self.Role.SYSTEM, content=instructions), self.Message(role=self.Role.USER, content=text)]
            return "".join([t async for t in self.engine.stream(messages, model=self.model, temperature=0.2, max_tokens=max_tokens, num_ctx=8192)])
        return self.loop.run_until_complete(run()).strip()

    def warm_up(self):
        """Load the model into memory now, so the first real question is not slow."""
        self.history = [self.Message(role=self.Role.USER, content="Say ok.")]
        self.loop.run_until_complete(self._sentences(lambda s: None, 3))
        self.history = []

    def reply(self, text, emit, facts=None):
        asked = f"{text}\n\nWeb results:\n{facts}\n\nAnswer my question from these results." if facts else text
        self.history.append(self.Message(role=self.Role.USER, content=asked))
        # Only add memories that fit the question, because a longer prompt makes her slower
        facts_about_it = self.memory.for_model(text) if self.memory else ""
        known = f" {THEM.capitalize() if THEM == 'the user' else THEM} told you these facts, where 'my' and 'I' mean them:\n{facts_about_it}" if facts_about_it else ""
        full = self.loop.run_until_complete(self._sentences(emit, MAX_ANSWER_TOKENS, known))
        # Remember only the question, not the web results, so later answers stay fast
        self.history[-1] = self.Message(role=self.Role.USER, content=text)
        self.history.append(self.Message(role=self.Role.ASSISTANT, content=full))
