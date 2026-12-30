"""Module 5: Strands investigation agent.

The agent (Groq GPT-OSS through Strands' OpenAI-compatible provider) decides which
graph tool to call. Each tool runs fixed, parameterized Cypher from src/retrieval.py.
The agent then writes the answer from the tool results only.

Every tool result is also recorded, so check_grounding() can verify the final answer
against exactly the evidence the agent retrieved.
"""
import logging
import os

import openai
from dotenv import load_dotenv
from strands import Agent, tool
from strands.models.openai import OpenAIModel

from src import retrieval
from src.llm import SYSTEM_PROMPT, check_grounding, model_name, normalize_text

load_dotenv()

GROQ_BASE_URL = "https://api.groq.com/openai/v1"

AGENT_PROMPT = SYSTEM_PROMPT + """

How to work:
- Always call at least one tool before answering. Never answer from memory.
- Pick the tool that matches the question:
  accounts of a customer -> get_customer_accounts
  money path between two customers -> find_transaction_paths
  intermediary / hub / mule-like accounts -> find_common_intermediaries
  shared devices -> find_shared_devices
  explain a customer's connections, or why they might deserve review -> get_customer_network
  latest / most recent / newest transactions or transfers -> get_recent_transactions
  new suspicious activity in investigation lab (since the checkpoint) -> detect_new_suspicious_activity
- You may call several tools if the question needs it.
- If a tool returns an error (for example, customer not found or ambiguous), report it.

For investigation lab findings:
- Include all customer IDs, account IDs, transaction IDs, amounts and timestamps from evidence
- Distinguish historical alerts from newly observed transaction activity
- Explain WHY the pattern was flagged (amounts, timing, historical connections, shared devices)
- Use phrases like "may warrant review", "deserves analyst attention", "potential indicator"
- State that detected patterns are investigation leads, not proof of financial crime
- Never claim fraud is proven or customers are guilty"""

# Evidence collected during the current question: [{"tool", "args", "result"}, ...]
EVIDENCE_LOG: list[dict] = []


def _record(name: str, args: dict, result: dict) -> dict:
    EVIDENCE_LOG.append({"tool": name, "args": args, "result": result})
    return result


@tool
def get_customer_accounts(customer: str) -> dict:
    """List the bank accounts owned by a customer.

    Args:
        customer: Customer ID (for example "C005") or full or partial name (for example "Vikram").
    """
    return _record("get_customer_accounts", {"customer": customer},
                   retrieval.get_customer_accounts(customer))


@tool
def find_transaction_paths(from_customer: str, to_customer: str, max_hops: int = 4) -> dict:
    """Find money paths (chains of transfers, in time order) from one customer's accounts to another's.

    Args:
        from_customer: Sending customer ID or name.
        to_customer: Receiving customer ID or name.
        max_hops: Maximum number of transfers in a path, 1 to 6. Default 4.
    """
    args = {"from_customer": from_customer, "to_customer": to_customer, "max_hops": max_hops}
    return _record("find_transaction_paths", args,
                   retrieval.find_transaction_paths(from_customer, to_customer, max_hops))


@tool
def find_common_intermediaries(min_senders: int = 3) -> dict:
    """Find accounts that receive money from several different customers and pass it on to others.

    Args:
        min_senders: Minimum number of distinct sending customers. Default 3.
    """
    return _record("find_common_intermediaries", {"min_senders": min_senders},
                   retrieval.find_common_intermediaries(min_senders))


@tool
def find_shared_devices(customer: str = "") -> dict:
    """Find devices used by more than one customer.

    Args:
        customer: Optional customer ID or name. Leave empty to list all shared devices.
    """
    return _record("find_shared_devices", {"customer": customer},
                   retrieval.find_shared_devices(customer or None))


@tool
def get_customer_network(customer: str) -> dict:
    """Get a customer's full network: accounts, all transfers in and out, shared devices,
    and review indicators (time-ordered round trips, near-threshold amounts, high-risk counterparties).

    Args:
        customer: Customer ID or name.
    """
    return _record("get_customer_network", {"customer": customer},
                   retrieval.get_customer_network(customer))


@tool
def get_recent_transactions(limit: int = 10, customer: str = "") -> dict:
    """List the most recent transfers, newest first by transaction time. Includes both
    workshop and Investigation Lab transactions (lab_data tells them apart).

    Args:
        limit: How many transfers to return, 1 to 50. Default 10.
        customer: Optional customer ID or name; only transfers this customer sent or received.
    """
    args = {"limit": limit, "customer": customer}
    return _record("get_recent_transactions", args,
                   retrieval.get_recent_transactions(limit, customer or None))


@tool
def detect_new_suspicious_activity() -> dict:
    """
    Investigate newly added transactions for suspicious patterns since the last investigation checkpoint.
    
    Returns detected patterns including:
    - Multi-hop transaction chains
    - Near-threshold structuring indicators
    - Connections to customers with historical alerts
    - Shared device associations
    
    Use this when asked about new or recent suspicious activity in the investigation lab.
    """
    return _record("detect_new_suspicious_activity", {},
                   retrieval.detect_new_suspicious_patterns())


TOOLS = [get_customer_accounts, find_transaction_paths, find_common_intermediaries,
         find_shared_devices, get_customer_network, get_recent_transactions,
         detect_new_suspicious_activity]


def create_agent(callback_handler=None) -> Agent:
    """Build the agent. callback_handler=None keeps Strands from streaming text to stdout."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set in .env")
    model = OpenAIModel(
        client_args={"api_key": api_key, "base_url": GROQ_BASE_URL},
        model_id=model_name(),
        params={
            "temperature": 0.2,
            "max_completion_tokens": 2048,
            "reasoning_effort": os.getenv("GROQ_REASONING_EFFORT", "low"),
            # Groq-specific: do not send the model's reasoning back. Strands cannot replay it
            # in multi-turn history and would log a warning on every question.
            "extra_body": {"include_reasoning": False},
        },
    )
    return Agent(model=model, tools=TOOLS, system_prompt=AGENT_PROMPT,
                 callback_handler=callback_handler)


# All evidence retrieved so far in each conversation, keyed by agent. A follow-up question
# may be answered from evidence fetched in an earlier turn, so grounding checks use all of it.
_CONVERSATION_EVIDENCE: dict[int, list[dict]] = {}


log = logging.getLogger(__name__)

# Groq occasionally rejects a tool call that GPT-OSS formatted badly. That is transient,
# so ask() retries exactly once for this error. Every other error is raised as before.
_MALFORMED_TOOL_CALL = "Failed to parse tool call arguments"


def _is_malformed_tool_call(exc: Exception) -> bool:
    return isinstance(exc, openai.APIError) and _MALFORMED_TOOL_CALL in str(exc)


def ask(agent: Agent, question: str) -> dict:
    """Run one question through the agent and return the answer plus its evidence trail."""
    EVIDENCE_LOG.clear()
    history_length = len(agent.messages)
    try:
        result = agent(question)
    except Exception as exc:
        if not _is_malformed_tool_call(exc):
            raise
        log.warning("Groq rejected a malformed tool call; retrying the question once.")
        del agent.messages[history_length:]   # drop the failed partial turn, keep earlier history
        EVIDENCE_LOG.clear()
        result = agent(question)              # a second failure is raised to the caller
    answer = normalize_text(str(result))
    this_turn = list(EVIDENCE_LOG)
    history = _CONVERSATION_EVIDENCE.setdefault(id(agent), [])
    history.extend(this_turn)
    return {
        "question": question,
        "answer": answer,
        "tools_called": [{"tool": e["tool"], "args": e["args"]} for e in this_turn],
        "evidence": this_turn,
        "used_earlier_evidence": not this_turn and bool(history),
        "grounding": check_grounding(answer, {"tool_results": history}),
    }


def forget_conversation(agent: Agent) -> None:
    """Drop the stored evidence for a conversation (used by /reset)."""
    _CONVERSATION_EVIDENCE.pop(id(agent), None)
