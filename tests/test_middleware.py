"""The two middlewares that work around hosted Phi, and the researcher's search query and retry."""

import asyncio
from types import SimpleNamespace

from agent_framework import Message

import researcher
from common import InlineInstructions
from researcher import SearchFirst, query_for


def run_middleware(mw, messages):
    called = []

    async def call_next():
        called.append(True)

    ctx = SimpleNamespace(messages=messages)
    asyncio.run(mw.process(ctx, call_next))
    assert called == [True]
    return ctx.messages


# InlineInstructions: Phi ignores the system message, so instructions go into the last user message.


def test_instructions_go_into_last_user_message():
    msgs = run_middleware(
        InlineInstructions("  Be brief.  "),
        [Message("user", ["first"]), Message("assistant", ["reply"]), Message("user", ["second"])],
    )
    assert msgs[0].text == "first"
    assert msgs[1].text == "reply"
    assert msgs[2].role == "user" and msgs[2].text == "Be brief.\n\nsecond"


def test_instructions_skip_trailing_non_user_message():
    msgs = run_middleware(InlineInstructions("Do X."), [Message("user", ["ask"]), Message("assistant", ["a"])])
    assert msgs[0].text == "Do X.\n\nask"
    assert msgs[1].text == "a"


# query_for: the topic, plus the judge's feedback on a retry.


def test_query_is_topic():
    assert query_for("  Curling\nmore lines") == "Curling"


def test_query_adds_feedback_on_retry():
    prompt = "Curling\n\nYour last research was judged insufficient. Feedback: Add more detail on the rules."
    assert query_for(prompt) == "Curling. Add more detail on the rules."


def test_query_feedback_is_capped():
    assert query_for("Curling\nFeedback: " + "x" * 1000) == "Curling. " + "x" * 400


# SearchFirst: results go into the same message as the request.


def test_search_results_join_the_request(monkeypatch):
    queries = []
    monkeypatch.setattr(researcher, "web_search", lambda q: queries.append(q) or "RESULTS")
    msgs = run_middleware(SearchFirst(), [Message("user", ["Curling"])])
    assert queries == ["Curling"]
    assert msgs[0].text == "Curling\n\nWeb search results for this request:\n\nRESULTS"


# web_search: one retry, rephrased, when the content filter blocks a bare topic.


def response(blocked, text="answer", urls=()):
    sources = [SimpleNamespace(url=u) for u in urls]
    return SimpleNamespace(
        incomplete_details=SimpleNamespace(reason="content_filter") if blocked else None,
        status="incomplete" if blocked else "completed",
        output_text=text,
        output=[
            SimpleNamespace(type="web_search_call", action=SimpleNamespace(sources=sources)),
            SimpleNamespace(
                type="message",
                content=[SimpleNamespace(annotations=[SimpleNamespace(type="url_citation", url=u) for u in urls])],
            ),
        ],
    )


def fake_search(monkeypatch, responses):
    queries = []

    def search(q):
        queries.append(q)
        return responses[len(queries) - 1]

    monkeypatch.setattr(researcher, "_search", search)
    return queries


def test_search_lists_sources_once(monkeypatch):
    fake_search(monkeypatch, [response(False, urls=["https://a", "https://b", "https://a"])])
    assert researcher.web_search("Curling") == "answer\n\nSources:\n- https://a\n- https://b"


def test_blocked_search_retries_rephrased(monkeypatch):
    queries = fake_search(monkeypatch, [response(True), response(False, urls=["https://a"])])
    assert researcher.web_search("Curling") == "answer\n\nSources:\n- https://a"
    assert queries == ["Curling", "Find comprehensive, factual information about: Curling"]


def test_blocked_twice_says_so(monkeypatch):
    queries = fake_search(monkeypatch, [response(True), response(True)])
    out = researcher.web_search("Curling")
    assert len(queries) == 2
    assert out == "The search for 'Curling' was blocked by the content filter. No results."
