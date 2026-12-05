"""LLM backend via the Devin CLI (`devin -p`).

The plan's models include free tiers (swe-2-1 family), so no API key is
needed — just the local devin login. If devin is unavailable or errors,
callers must fall back to deterministic behaviour: the demo never depends
on the LLM producing a number.
"""
from __future__ import annotations

import os
import shutil
import subprocess

DEFAULT_MODEL = os.environ.get("DEVIN_MODEL", "swe-2-1-medium")
TIMEOUT_S = int(os.environ.get("DEVIN_TIMEOUT", "90"))


class DevinCLI:
    """One-shot completions through `devin -p`."""

    def __init__(self, model: str = DEFAULT_MODEL):
        self.model = model

    @property
    def available(self) -> bool:
        return shutil.which("devin") is not None

    def complete(self, prompt: str, system: str | None = None) -> str | None:
        if not self.available:
            return None
        full = f"{system}\n\n{prompt}" if system else prompt
        try:
            out = subprocess.run(
                ["devin", "-p", full, "--model", self.model],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=TIMEOUT_S,
            )
        except subprocess.TimeoutExpired:
            return None
        if out.returncode != 0 or not out.stdout.strip():
            return None
        return out.stdout.strip()


def classify_intent(text: str, llm: DevinCLI) -> dict | None:
    """Map a free-text reply to a structured intent. Never computes amounts.

    Returns {"intent": str, "params": {...}} or None if the LLM is down /
    unparseable — the caller then uses the keyword fallback.
    """
    import json

    system = (
        "You are an intent parser inside a treasury CLI. Output ONLY compact "
        "JSON, no prose, no markdown. Intents: confirm, dismiss, draft, "
        "simulate, next, explain, export, quit, question. "
        "For dismiss/confirm include params.reason if the user gave one. "
        "For simulate include params.scenario (list of contract scenario "
        "items: delay/remove/one_off) if extractable."
    )
    raw = llm.complete(f'User said: "{text}"', system=system)
    if not raw:
        return None
    try:
        start = raw.index("{")
        return json.loads(raw[start:raw.rindex("}") + 1])
    except (ValueError, json.JSONDecodeError):
        return None


def rephrase_for_client(text: str, tone: str, llm: DevinCLI) -> str | None:
    """Optional polish of a deterministic draft. Returns None on failure —
    the caller keeps the deterministic version untouched."""
    system = (
        "Rewrite the message below as a short WhatsApp-style note from an "
        "accountant's assistant to a client. Keep every number and name "
        "identical. No new facts. Under 60 words." if tone == "whatsapp"
        else "Rewrite the message below as a short professional email. Keep "
        "every number and name identical. No new facts."
    )
    return llm.complete(text, system=system)
