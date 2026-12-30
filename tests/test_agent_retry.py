"""ask() retries exactly once on Groq's malformed tool-call error, and never on anything else.
Uses a fake agent, so no Groq or Neo4j calls are made.

    pytest tests/test_agent_retry.py
"""
import httpx
import openai
import pytest

from src import agent as agent_module

MALFORMED = "Failed to parse tool call arguments as JSON"


def _api_error(message: str) -> openai.APIError:
    return openai.APIError(message, httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"),
                           body=None)


class FakeAgent:
    """Behaves like a Strands Agent for ask(): callable, with a mutable messages list."""

    def __init__(self, failures: int, error: Exception | None = None):
        self.messages = [{"role": "user", "content": [{"text": "an earlier question"}]}]
        self.calls = 0
        self.failures = failures
        self.error = error or _api_error(MALFORMED)

    def __call__(self, question: str) -> str:
        self.calls += 1
        self.messages.append({"role": "user", "content": [{"text": question}]})
        if self.calls <= self.failures:
            raise self.error
        self.messages.append({"role": "assistant", "content": [{"text": "No customer matches."}]})
        return "No customer matches."


@pytest.fixture
def make_agent():
    created = []

    def _make(*args, **kwargs):
        a = FakeAgent(*args, **kwargs)
        created.append(a)
        return a

    yield _make
    for a in created:
        agent_module.forget_conversation(a)


def test_malformed_tool_call_is_retried_once_and_history_is_clean(make_agent):
    fake = make_agent(failures=1)
    out = agent_module.ask(fake, "Which accounts belong to John Smith?")
    assert fake.calls == 2
    assert out["answer"] == "No customer matches."
    # earlier question + this question once + the answer: the failed partial turn was removed
    assert [m["role"] for m in fake.messages] == ["user", "user", "assistant"]
    assert sum(m["content"][0]["text"] == "Which accounts belong to John Smith?" for m in fake.messages) == 1


def test_second_malformed_failure_is_raised(make_agent):
    fake = make_agent(failures=2)
    with pytest.raises(openai.APIError, match="Failed to parse tool call"):
        agent_module.ask(fake, "q")
    assert fake.calls == 2


@pytest.mark.parametrize("error", [
    _api_error("Rate limit reached for model"),     # other API errors: no retry
    RuntimeError("Neo4j is down"),                    # non-API errors: no retry
])
def test_other_errors_are_not_retried(make_agent, error):
    fake = make_agent(failures=1, error=error)
    with pytest.raises(type(error)):
        agent_module.ask(fake, "q")
    assert fake.calls == 1
