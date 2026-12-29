"""Module 4: turn retrieved graph evidence into a grounded natural-language answer with Groq.

The LLM never sees the database. It only sees the JSON evidence that src/retrieval.py
returned, plus strict rules about how to use it. check_grounding() then verifies that
every ID the model mentions actually appears in that evidence.
"""
import json
import os
import re

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

SYSTEM_PROMPT = """You are an assistant for bank investigation analysts.
You explain relationships in a transaction network using ONLY the graph evidence provided.

Rules:
1. Use only facts in the EVIDENCE JSON. Do not invent customers, accounts, devices,
   transactions, amounts, dates or relationships.
2. Cite IDs inline in parentheses, for example "Vikram Rao (C005) owns A007".
3. Amounts have no currency. Write them as plain numbers (9,400). Never add $, USD or any currency.
4. Only state a trend (increasing, decreasing, same day, within an hour) if it is true for
   every number or timestamp involved. Check before you write it. Count items exactly.
5. Group transactions by the counterparty actually shown in that transaction. When you
   describe a group ("same day", "near threshold"), include only transactions that fit it.
   Do not describe the nature of relationships between people (partner, associate, family).
6. If the evidence is empty, contains an error, or does not answer the question, say so plainly.
7. Describe patterns as indicators that may deserve further review. Never state or imply
   that fraud or money laundering is proven. Do not accuse anyone.
8. Be concise: a one or two sentence answer, then bullet points with the supporting evidence.
   Plain text and simple Markdown only. No 【】 citation markers or tool names in the answer.
9. All data is synthetic workshop data."""

_client = None

ID_PATTERN = re.compile(r"\b[CADT]\d{3}\b")


def get_client() -> Groq:
    global _client
    if _client is None:
        if not os.getenv("GROQ_API_KEY"):
            raise RuntimeError("GROQ_API_KEY is not set in .env")
        _client = Groq()  # reads GROQ_API_KEY from the environment
    return _client


def model_name() -> str:
    # GPT-OSS on Groq: "openai/gpt-oss-120b" (better reasoning) or "openai/gpt-oss-20b" (faster)
    return os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def answer_from_evidence(question: str, evidence: dict) -> str:
    """Ask Groq to answer the question using only the supplied evidence."""
    response = get_client().chat.completions.create(
        model=model_name(),
        temperature=0.2,                  # low = consistent answers for a demo
        max_completion_tokens=2048,       # reasoning tokens count toward this limit
        reasoning_effort=os.getenv("GROQ_REASONING_EFFORT", "low"),  # low | medium | high
        include_reasoning=False,          # return only the final answer, not the model's reasoning
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"QUESTION:\n{question}\n\nEVIDENCE (JSON from Neo4j):\n"
                           f"{json.dumps(evidence, indent=1)}",
            },
        ],
    )
    return normalize_text(response.choices[0].message.content)


# GPT-OSS often emits narrow/no-break spaces and non-breaking hyphens, which some
# Windows consoles drop or mangle ("KaranMalhotra"). Convert them to plain ASCII.
_UNICODE_FIXES = str.maketrans({"\u202f": " ", "\u00a0": " ", "\u2009": " ",
                                "\u2011": "-", "\u2010": "-"})


def normalize_text(text: str) -> str:
    return text.translate(_UNICODE_FIXES).strip()


def check_grounding(answer: str, evidence: dict) -> dict:
    """List IDs in the answer that do not appear anywhere in the evidence."""
    evidence_text = json.dumps(evidence)
    mentioned = sorted(set(ID_PATTERN.findall(answer)))
    unsupported = [i for i in mentioned if i not in evidence_text]
    return {"ids_mentioned": mentioned, "unsupported_ids": unsupported,
            "grounded": not unsupported}
