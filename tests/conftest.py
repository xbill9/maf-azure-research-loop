"""Offline tests: every remote agent and model call is replaced by a fake, so nothing reaches Azure.

The agents import each other by bare module name, so agents/ and app/ go on sys.path.
"""

import os
import sys
from types import SimpleNamespace

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "agents"))
sys.path.insert(0, os.path.join(ROOT, "app"))


class FakeAgent:
    """Stands in for an A2AAgent: replies from a list (or a function of the prompt) and records prompts."""

    def __init__(self, name, replies, state=None):
        self.name = name
        self.replies = replies
        self.state = state  # an a2a TaskState for every reply, or None for no task
        self.prompts = []

    async def run(self, prompt):
        self.prompts.append(prompt)
        if callable(self.replies):
            text = self.replies(prompt)
        else:
            text = self.replies[min(len(self.prompts), len(self.replies)) - 1]
        raw = [SimpleNamespace(status=SimpleNamespace(state=self.state))] if self.state is not None else []
        return SimpleNamespace(text=text, raw_representation=raw)
