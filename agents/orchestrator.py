"""Orchestrator: ADK's SequentialAgent(LoopAgent(researcher, judge, checker), builder)
as one MAF workflow over three remote A2A agents.

    research -> judge --fail, rounds left--> research   (at most MAX_ROUNDS rounds)
                judge --pass--> build

Each step is an executor that calls its remote agent and sends a typed message on. The
conditional edges read the judge's verdict from that message, so the round limit lives
on the edge, the way ADK's LoopAgent holds max_iterations.
"""

import logging
import os
import sys
import time
from dataclasses import dataclass

from a2a.types import TaskState
from agent_framework import Executor, WorkflowBuilder, WorkflowContext, handler
from agent_framework.a2a import A2AAgent

MAX_ROUNDS = int(os.environ.get("MAX_ROUNDS", "3"))  # ADK LoopAgent max_iterations=3
TIMEOUT = float(os.environ.get("A2A_TIMEOUT", "1800"))
log = logging.getLogger("orchestrator")


@dataclass
class Findings:
    topic: str
    research: str
    round: int


@dataclass
class Verdict:
    topic: str
    research: str
    round: int
    status: str
    feedback: str


def remote(name: str, default_url: str) -> A2AAgent:
    return A2AAgent(name=name, url=os.environ.get(f"{name.upper()}_URL", default_url), timeout=TIMEOUT)


class RemoteFailure(RuntimeError):
    pass


async def ask(agent: A2AAgent, prompt: str) -> str:
    """The remote agent's reply text; raises if its task failed.

    For a failed task with no artifacts, A2AAgent hands back the task's last history
    entry, which is the caller's own prompt, as an ordinary reply.
    """
    reply = await agent.run(prompt)
    for raw in reply.raw_representation or []:
        state = getattr(getattr(raw, "status", None), "state", None)
        if state in (TaskState.TASK_STATE_FAILED, TaskState.TASK_STATE_REJECTED, TaskState.TASK_STATE_CANCELED):
            raise RemoteFailure(f"{agent.name} task {TaskState.Name(state)}")
    return reply.text


def parse_verdict(text: str) -> tuple[str, str]:
    """('pass' | 'fail', feedback) from the judge's JSON reply, as ADK's EscalationChecker read it.
    A reply that is not a valid JudgeFeedback counts as a fail."""
    from common import JudgeFeedback

    try:
        fb = JudgeFeedback.model_validate_json(text[text.index("{") : text.rindex("}") + 1])
        return fb.status, fb.feedback
    except ValueError:
        return "fail", text


class Research(Executor):
    def __init__(self):
        super().__init__(id="researcher")
        self.agent = remote("researcher", "http://localhost:8001/")

    @handler
    async def start(self, topic: str, ctx: WorkflowContext[Findings]) -> None:
        await ctx.send_message(Findings(topic, await ask(self.agent, topic), 1))

    @handler
    async def retry(self, v: Verdict, ctx: WorkflowContext[Findings]) -> None:
        prompt = f"{v.topic}\n\nYour last research was judged insufficient. Feedback: {v.feedback}"
        await ctx.send_message(Findings(v.topic, await ask(self.agent, prompt), v.round + 1))


class Judge(Executor):
    def __init__(self):
        super().__init__(id="judge")
        self.agent = remote("judge", "http://localhost:8002/")

    @handler
    async def judge(self, f: Findings, ctx: WorkflowContext[Verdict]) -> None:
        reply = await ask(self.agent, f"User's original request: {f.topic}\n\nresearch_findings:\n{f.research}")
        status, feedback = parse_verdict(reply)
        log.info("round=%d research_chars=%d verdict=%s feedback=%r", f.round, len(f.research), status, feedback[:300])
        await ctx.send_message(Verdict(f.topic, f.research, f.round, status, feedback))


class Build(Executor):
    def __init__(self):
        super().__init__(id="content_builder")
        self.agent = remote("content_builder", "http://localhost:8003/")

    @handler
    async def build(self, v: Verdict, ctx: WorkflowContext[None, str]) -> None:
        await ctx.yield_output(
            await ask(self.agent, f"User's original request: {v.topic}\n\nresearch_findings:\n{v.research}")
        )


def passed(v: Verdict) -> bool:
    return v.status == "pass"


def failed(v: Verdict) -> bool:
    """Loop back only while rounds remain: ADK's LoopAgent stops after max_iterations."""
    return v.status == "fail" and v.round < MAX_ROUNDS


def build_workflow():
    research, judge, build = Research(), Judge(), Build()
    return (
        WorkflowBuilder(start_executor=research, max_iterations=2 * MAX_ROUNDS + 2)
        .add_edge(research, judge)
        .add_edge(judge, research, condition=failed)
        .add_edge(judge, build, condition=passed)
        .build()
    )


async def events(topic: str):
    """Yield (kind, payload) as the workflow runs: ("start"|"stop", executor id), ("verdict", Verdict),
    ("course", text). Stage timings come from the start/stop pairs.

    A failing executor's exception comes out of the run itself, message intact. The failure events
    carry only its class name (MAF keeps the message for SENSITIVE_DATA_ENABLED), so they are raised
    from only when the run ends without raising.
    """
    wf = build_workflow()
    failure = None
    async for ev in wf.run(topic, stream=True):
        if ev.type == "executor_invoked":
            yield "start", ev.executor_id
        elif ev.type == "executor_completed":
            yield "stop", ev.executor_id
            for msg in getattr(ev, "data", None) or []:
                if isinstance(msg, Verdict):
                    yield "verdict", msg
        elif ev.type == "output":
            yield "course", ev.data
        elif ev.type in ("failed", "executor_failed", "error") and failure is None:
            failure = f"{ev.type}: {getattr(ev, 'details', None) or getattr(ev, 'data', None)}"
    if failure:
        raise RuntimeError(failure)


async def run(topic: str):
    stages, started, verdicts, course = [], {}, [], ""
    async for kind, payload in events(topic):
        if kind == "start":
            started[payload] = time.time()
        elif kind == "stop":
            stages.append((payload, time.time() - started.pop(payload)))
        elif kind == "verdict":
            verdicts.append(payload.status)
        elif kind == "course":
            course = payload
    return stages, verdicts, course


def main(topic: str) -> None:
    import asyncio

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    t0 = time.time()
    stages, verdicts, course = asyncio.run(run(topic))
    print(f"total_s={time.time() - t0:.1f} order={[n for n, _ in stages]} verdicts={verdicts}")
    for node, secs in stages:
        print(f"  {node:16s} {secs:6.1f} s")
    print("\n" + (course.strip() or "(no course: the judge never passed the research)"))


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]) or "Curling")
