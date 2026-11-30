"""The web app's NDJSON stream, with the workflow's events faked."""

import asyncio
import json

import main
from fastapi.testclient import TestClient

from orchestrator import Verdict


def stream(monkeypatch, fake_events, heartbeat=20.0):
    monkeypatch.setattr(main, "events", fake_events)
    monkeypatch.setattr(main, "HEARTBEAT", heartbeat)
    with TestClient(main.app) as client:
        r = client.post("/api/chat_stream", json={"message": "Curling"})
    assert r.status_code == 200
    return r.text.split("\n")[:-1]  # every line ends with a newline


def parsed(lines):
    return [json.loads(x) for x in lines if x]


def verdict(status, round_):
    return Verdict("Curling", "r", round_, status, "f")


def test_progress_and_course(monkeypatch):
    async def events(topic):
        assert topic == "Curling"
        for item in [
            ("start", "researcher"),
            ("stop", "researcher"),
            ("start", "judge"),
            ("verdict", verdict("fail", 1)),
            ("start", "researcher"),
            ("start", "judge"),
            ("verdict", verdict("pass", 2)),
            ("start", "content_builder"),
            ("course", "  # Course\n"),
        ]:
            yield item

    out = parsed(stream(monkeypatch, events))
    assert [o["type"] for o in out] == ["progress"] * 7 + ["result"]
    assert out[0]["text"].endswith("(round 1)")
    assert out[3]["text"].endswith("(round 2)")
    assert out[2]["text"] == "⚖️ Judge verdict: fail"
    assert out[6]["text"] == "✍️ Content Builder is writing the course..."
    assert out[-1]["text"] == "# Course"


def test_no_course_says_how_many_rounds(monkeypatch):
    async def events(topic):
        for _ in range(3):
            yield "start", "researcher"
            yield "verdict", verdict("fail", 1)

    out = parsed(stream(monkeypatch, events))
    assert out[-1] == {"type": "result", "text": "# No course\n\nThe judge did not pass the research in 3 round(s)."}


def test_workflow_error_becomes_the_result(monkeypatch):
    async def events(topic):
        yield "start", "researcher"
        raise RuntimeError("boom")

    out = parsed(stream(monkeypatch, events))
    assert out[-1]["type"] == "result"
    assert out[-1]["text"] == "# Error\n\nThe pipeline failed: `RuntimeError: boom`"


def test_blank_line_heartbeat_while_waiting(monkeypatch):
    async def events(topic):
        await asyncio.sleep(0.5)
        yield "course", "# Course"

    lines = stream(monkeypatch, events, heartbeat=0.05)
    assert lines[-1] == json.dumps({"type": "result", "text": "# Course"})
    assert lines.count("") >= 3
    assert set(lines[:-1]) == {""}


def test_healthz():
    with TestClient(main.app) as client:
        assert client.get("/healthz").json() == {"ok": True}
