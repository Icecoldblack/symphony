"""The language model. It runs locally in Ollama and we reach it through OpenJarvis."""
import asyncio
import datetime
import re
import sys

from phrases import SYSTEM
from settings import MAX_ANSWER_TOKENS, MEMORY


class Brain:
    def __init__(self):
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
        self.history = []

    async def _sentences(self, emit, max_tokens):
        """Stream an answer and hand over each sentence as soon as it is finished.

        This lets her start talking before the whole answer exists.
        """
        today = datetime.date.today().strftime(" Today is %A, %B %-d, %Y.")
        messages = [self.Message(role=self.Role.SYSTEM, content=SYSTEM + today), *self.history[-MEMORY:]]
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

    def warm_up(self):
        """Load the model into memory now, so the first real question is not slow."""
        self.history = [self.Message(role=self.Role.USER, content="Say ok.")]
        self.loop.run_until_complete(self._sentences(lambda s: None, 3))
        self.history = []

    def reply(self, text, emit, facts=None):
        asked = f"{text}\n\nWeb results:\n{facts}\n\nAnswer my question from these results." if facts else text
        self.history.append(self.Message(role=self.Role.USER, content=asked))
        full = self.loop.run_until_complete(self._sentences(emit, MAX_ANSWER_TOKENS))
        # Remember only the question, not the web results, so later answers stay fast
        self.history[-1] = self.Message(role=self.Role.USER, content=text)
        self.history.append(self.Message(role=self.Role.ASSISTANT, content=full))
