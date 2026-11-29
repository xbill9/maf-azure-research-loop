"""A stand-in judge that fails every submission, to exercise the fail path of the loop.

Serve it on 8012 and point the orchestrator's JUDGE_URL at it: the researcher should
run MAX_ROUNDS times, the judge MAX_ROUNDS times, and the content builder never.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "agents"))
from agent_framework import Agent

from common import model, serve

stub = Agent(
    model(),
    name="judge",
    description="Stand-in judge that fails every submission.",
    instructions='Reply with exactly this JSON and nothing else: {"status": "fail", "feedback": "Add more detail on the rules."}',
)

if __name__ == "__main__":
    serve(stub, 8012, max_tokens=128)
