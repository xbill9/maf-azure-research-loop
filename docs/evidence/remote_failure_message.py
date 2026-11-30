"""What the caller sees when a remote agent's A2A task fails, for the orchestrator in the given directory.

    python3 docs/evidence/remote_failure_message.py <agents dir>

The three remote agents are stand-ins: the researcher and builder answer, the judge's task FAILED.
"""

import asyncio
import sys
from types import SimpleNamespace

sys.path.insert(0, sys.argv[1])
import orchestrator  # noqa: E402
from a2a.types import TaskState  # noqa: E402


class Stub:
    def __init__(self, name, state=None):
        self.name, self.state = name, state

    async def run(self, prompt):
        raw = [SimpleNamespace(status=SimpleNamespace(state=self.state))] if self.state else []
        return SimpleNamespace(text=prompt, raw_representation=raw)


agents = {
    "researcher": Stub("researcher"),
    "judge": Stub("judge", TaskState.TASK_STATE_FAILED),
    "content_builder": Stub("content_builder"),
}
orchestrator.remote = lambda name, url: agents[name]
try:
    asyncio.run(orchestrator.run("Curling"))
    print("no exception")
except Exception as e:
    print(f"{type(e).__name__}: {e}")
