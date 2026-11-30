import asyncio
import json

import pytest
from a2a.types import TaskState
from conftest import FakeAgent

import orchestrator
from orchestrator import RemoteFailure, Verdict, ask, failed, parse_verdict, passed

PASS = json.dumps({"status": "pass", "feedback": "Good."})
FAIL = json.dumps({"status": "fail", "feedback": "Add more detail on the rules."})


# parse_verdict: the judge's reply text -> (status, feedback); anything invalid is a fail.


def test_verdict_pass():
    assert parse_verdict(PASS) == ("pass", "Good.")


def test_verdict_fail():
    assert parse_verdict(FAIL) == ("fail", "Add more detail on the rules.")


def test_verdict_json_inside_prose_and_fence():
    assert parse_verdict(f"Here is my verdict:\n```json\n{PASS}\n```\nThanks.") == ("pass", "Good.")


@pytest.mark.parametrize(
    "reply",
    [
        "The research looks fine.",  # no JSON at all
        '{"status": "pass"',  # unclosed
        '{"status": "maybe", "feedback": "x"}',  # status outside pass/fail
        '{"status": "pass"}',  # feedback missing
        '{"verdict": "pass", "feedback": "x"}',  # wrong key
        "",
    ],
)
def test_invalid_verdict_is_fail(reply):
    status, feedback = parse_verdict(reply)
    assert status == "fail"
    assert feedback == reply


# Edge conditions: loop back on fail only while rounds remain.


def verdict(status, round_):
    return Verdict("t", "r", round_, status, "f")


def test_edges(monkeypatch):
    monkeypatch.setattr(orchestrator, "MAX_ROUNDS", 3)
    assert failed(verdict("fail", 1)) and failed(verdict("fail", 2))
    assert not failed(verdict("fail", 3))
    assert not failed(verdict("pass", 1))
    assert passed(verdict("pass", 3)) and not passed(verdict("fail", 1))


# ask(): a failed remote task must raise, never come back as the caller's own prompt.


@pytest.mark.parametrize(
    "state", [TaskState.TASK_STATE_FAILED, TaskState.TASK_STATE_REJECTED, TaskState.TASK_STATE_CANCELED]
)
def test_ask_raises_on_failed_task(state):
    agent = FakeAgent("judge", ["the caller's own prompt"], state=state)
    with pytest.raises(RemoteFailure, match=TaskState.Name(state)):
        asyncio.run(ask(agent, "the caller's own prompt"))


@pytest.mark.parametrize("state", [TaskState.TASK_STATE_COMPLETED, None])
def test_ask_returns_text(state):
    assert asyncio.run(ask(FakeAgent("judge", ["reply"], state=state), "p")) == "reply"


# The whole workflow, with the three remote agents faked.


def fake_remotes(monkeypatch, judge_replies, rounds=3):
    monkeypatch.setattr(orchestrator, "MAX_ROUNDS", rounds)
    agents = {
        "researcher": FakeAgent("researcher", lambda p: f"research #{len(agents['researcher'].prompts)}"),
        "judge": FakeAgent("judge", judge_replies),
        "content_builder": FakeAgent("content_builder", ["# Course"]),
    }
    monkeypatch.setattr(orchestrator, "remote", lambda name, url: agents[name])
    return agents


def test_always_fail_stops_after_max_rounds(monkeypatch):
    agents = fake_remotes(monkeypatch, [FAIL])
    stages, verdicts, course = asyncio.run(orchestrator.run("Curling"))
    assert verdicts == ["fail", "fail", "fail"]
    assert course == ""
    assert [n for n, _ in stages] == ["researcher", "judge"] * 3
    assert len(agents["researcher"].prompts) == 3
    assert agents["content_builder"].prompts == []


def test_round_limit_follows_max_rounds(monkeypatch):
    fake_remotes(monkeypatch, [FAIL], rounds=5)
    _, verdicts, _ = asyncio.run(orchestrator.run("Curling"))
    assert verdicts == ["fail"] * 5


def test_pass_first_round_builds(monkeypatch):
    agents = fake_remotes(monkeypatch, [PASS])
    stages, verdicts, course = asyncio.run(orchestrator.run("Curling"))
    assert verdicts == ["pass"]
    assert course == "# Course"
    assert [n for n, _ in stages] == ["researcher", "judge", "content_builder"]
    assert agents["researcher"].prompts == ["Curling"]
    assert "research #1" in agents["content_builder"].prompts[0]


def test_pass_second_round_carries_feedback(monkeypatch):
    agents = fake_remotes(monkeypatch, [FAIL, PASS])
    _, verdicts, course = asyncio.run(orchestrator.run("Curling"))
    assert verdicts == ["fail", "pass"]
    assert course == "# Course"
    retry = agents["researcher"].prompts[1]
    assert retry.startswith("Curling\n") and "Feedback: Add more detail on the rules." in retry
    assert "research #2" in agents["judge"].prompts[1]
    assert "research #2" in agents["content_builder"].prompts[0]


def test_invalid_judge_reply_counts_as_fail(monkeypatch):
    fake_remotes(monkeypatch, ["I think it is fine.", PASS])
    _, verdicts, _ = asyncio.run(orchestrator.run("Curling"))
    assert verdicts == ["fail", "pass"]


def test_remote_failure_stops_the_workflow(monkeypatch):
    agents = fake_remotes(monkeypatch, [PASS])
    agents["judge"].state = TaskState.TASK_STATE_FAILED
    # MAF's error details carry the exception's class name, not its message.
    with pytest.raises(RuntimeError, match="executor_failed.*RemoteFailure"):
        asyncio.run(orchestrator.run("Curling"))
    assert agents["content_builder"].prompts == []
