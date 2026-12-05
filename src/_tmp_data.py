import json
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
BANK_LINES = Path("starter/data/bank_lines.jsonl")
INVOICE_SUFFIX = re.compile(r"\s+[a-z]{3}-[0-9]{4}(?:-[0-9]{2,3})?$")


def load_transactions() -> pd.DataFrame:
    path = ROOT / BANK_LINES
    if not path.is_file():
        path = ROOT / "keane-keith-pack" / BANK_LINES

    rows = []
    with path.open(encoding="utf-8") as bank_lines:
        for line in bank_lines:
            if not line.strip():
                continue
            row = json.loads(line)
            if row["client"] != "larkhall":
                continue
            rows.append(
                {
                    "date": row["date"],
                    "amount": row["amount"],
                    "counterparty": INVOICE_SUFFIX.sub("", " ".join(row["counterparty"].lower().split())),
                    "description": row["description"],
                    "tx_id": row["id"],
                    "balance": row.get("balance"),
                    "source_row": row["source"]["row"],
                    "source_file": row["source"]["file"],
                }
            )

    transactions = pd.DataFrame(
        rows,
        columns=[
            "date", "amount", "counterparty", "description", "tx_id",
            "balance", "source_row", "source_file",
        ],
    )
    return transactions.astype({"date": "datetime64[ns]", "amount": float, "balance": float})
