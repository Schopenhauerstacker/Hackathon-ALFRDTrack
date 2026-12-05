import json
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
BANK_LINES = ROOT / "keane-keith-pack" / "starter" / "data" / "bank_lines.jsonl"
DEFAULT_CLIENT = "larkhall"

_CARD_NUMBER = re.compile(r"\bcard\s+(?:[*x]+\s*)?\d+\b|(?:[*x]{2,}\s*)\d+\b")
_DATE = re.compile(r"\b(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b")
_REFERENCE = re.compile(r"\s+(?:(?:ref(?:erence)?|invoice|inv)\s*[:#]?\s*)?(?:[a-z]+[-/])?\d{3,}(?:[-/]\d+)*$")


def _normalize_counterparty(name: str) -> str:
    name = _CARD_NUMBER.sub("", name.casefold())
    name = _REFERENCE.sub("", name.strip())
    name = _DATE.sub("", name)
    return " ".join(name.split())


def load_transactions() -> pd.DataFrame:
    return load_client_transactions(DEFAULT_CLIENT)


def load_client_transactions(client: str) -> pd.DataFrame:
    columns = [
        "date", "amount", "counterparty", "description", "tx_id", "balance",
        "source_file", "source_row", "source_ref",
    ]
    records = []
    with BANK_LINES.open(encoding="utf-8") as bank_lines:
        for line in bank_lines:
            tx = json.loads(line)
            if tx["client"] != client:
                continue
            source = tx.get("source") or {}
            records.append((
                tx["date"], float(tx["amount_gbp"]),
                _normalize_counterparty(tx["counterparty"] or tx["description"]),
                tx["description"], tx["id"], float("nan"),
                source.get("file"), source.get("row"), source,
            ))
    frame = pd.DataFrame(records, columns=columns)
    frame["date"] = pd.to_datetime(frame["date"])
    return frame.sort_values(["date", "tx_id"], ignore_index=True)
