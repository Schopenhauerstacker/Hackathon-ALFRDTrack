# Larkhall transaction data dictionary

The engine reads `keane-keith-pack/starter/data/bank_lines.jsonl` (the starter
bank feed inside the bundled pack) and only uses records with `client == "larkhall"`.
The subset contains **389** transactions dated **2026-06-01 through 2026-11-30**
inclusive, all in **GBP**. There are **139** distinct source counterparty names,
or **51** after normalization. There are no reported balances in the JSONL.

| JSONL field | Type | Meaning |
| --- | --- | --- |
| `id` | string | Unique transaction ID, preserved verbatim as `tx_id`. |
| `client` | string | Client key; only `larkhall` is loaded. |
| `source.file` | string | Original bank CSV path relative to `keane-keith-pack/`. |
| `source.row` | integer | One-based row in that CSV (header is row 1). |
| `date` | ISO date string | Bank posting date; parsed as a pandas datetime. |
| `description` | string | Original bank narrative, retained as untrusted text. |
| `counterparty` | string | Counterparty label; lowercased and stripped of references, dates and card numbers for grouping. |
| `amount` | number | Signed amount in `currency` (outflows negative, inflows positive). |
| `currency` | string | ISO currency code; `GBP` for every Larkhall line. |
| `amount_gbp` | number | Signed GBP amount, used as the engine's `amount`. |
| `type` | string | Source transaction category. |
| `documents` | array | Related document references, when present. |

The loader adds a `balance` column of `NaN` values as required by the contract,
and retains the original CSV file and row in `source_file` and `source_row`.
The full location is preserved in `source_ref`, including page and line
instead of a row when the original source is a PDF.
Join edge `source_tx_ids` to `tx_id` to find the exact original rows.
