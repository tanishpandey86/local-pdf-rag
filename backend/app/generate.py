"""Prompt building + LLM calls."""
import re

import httpx
from openai import OpenAI

from .config import settings
from .schemas import ChatTurn, Source

SYSTEM_PROMPT = (
    "You answer questions using ONLY the numbered context passages provided. "
    "Cite the passages you used like [1], [2] right after each claim. "
    "If the context does not contain the answer, reply exactly: "
    "\"I couldn't find this in the documents.\" Do not use outside knowledge."
)

REWRITE_PROMPT = (
    "Rewrite the user's last question as a standalone question that makes sense without the conversation. "
    "Replace words like 'this', 'it', 'that', 'they' with what they refer to. "
    "If the question is already standalone, return it unchanged. "
    "Output ONLY the question, nothing else."
)

NOT_FOUND = "I couldn't find this in the documents."

_REFERENCE_WORDS = {
    "this", "that", "it", "its", "they", "them", "their", "these", "those", "he", "she",
    "above", "previous", "former", "latter", "more", "also", "another", "same",
}


def build_prompt(question: str, sources: list[Source]) -> str:
    ctx = "\n\n".join(f"[{s.id}] ({s.file}, p.{s.page})\n{s.snippet}" for s in sources)
    return f"Context:\n{ctx}\n\nQuestion: {question}\nAnswer:"


def strip_thinking(text: str) -> str:
    """Remove <think>...</think> blocks (useful for reasoning models like DeepSeek R1)."""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def _chat(prompt: str, system: str) -> str:
    if settings.llm_provider == "openai":
        client = OpenAI(api_key=settings.openai_api_key)
        resp = client.chat.completions.create(
            model=settings.openai_llm_model,
            temperature=0.1,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        )
        return resp.choices[0].message.content or ""

    r = httpx.post(
        f"{settings.ollama_url}/api/chat",
        json={
            "model": settings.ollama_llm_model,
            "stream": False,
            "options": {"temperature": 0.1, "num_ctx": 8192},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        },
        timeout=300,
    )
    r.raise_for_status()
    return r.json()["message"]["content"]


def _needs_rewrite(question: str) -> bool:
    words = re.findall(r"[a-z']+", question.lower())
    return len(words) <= 6 or any(w in _REFERENCE_WORDS for w in words)


def rewrite_question(question: str, history: list[ChatTurn]) -> str:
    """Turn a follow-up like 'what is the main use of this?' into a standalone question."""
    if not history or not _needs_rewrite(question):
        return question
    convo = "\n".join(f"{t.role.capitalize()}: {t.content[:600]}" for t in history[-6:])
    prompt = f"Conversation:\n{convo}\n\nLast question: {question}\n\nStandalone question:"
    try:
        out = strip_thinking(_chat(prompt, REWRITE_PROMPT)).strip().strip('"')
    except Exception:
        return question
    out = out.splitlines()[0].strip() if out else ""
    return out if 3 <= len(out) <= 400 else question


def answer(question: str, sources: list[Source]) -> str:
    if not sources:
        return NOT_FOUND
    return strip_thinking(_chat(build_prompt(question, sources), SYSTEM_PROMPT))