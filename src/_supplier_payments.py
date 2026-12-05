import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree

import pandas as pd
from pypdf import PdfReader

from ._counterparty import normalize_counterparty


_BANK_NAME_ALIASES = {
    "merton hygiene supplie": "merton hygiene supplies ltd",
    "southbank roaster spar": "southbank roaster spares ltd",
}
_CURRENCIES = {"£": "GBP", "$": "USD", "€": "EUR"}


@dataclass(frozen=True)
class SupplierInvoice:
    invoice_id: str
    supplier: str
    invoice_date: date
    due_date: date
    amount: Decimal
    currency: str
    source_file: str


def _read_pdf(path: Path, source_file: str) -> SupplierInvoice:
    text = "\n".join(page.extract_text() for page in PdfReader(path).pages)

    def field(label: str) -> str:
        match = re.search(rf"^{label} +(.+)$", text, re.MULTILINE)
        if match is None:
            raise ValueError(f"{source_file} is missing {label}")
        return match[1].strip()

    total = field("Total Payable")
    return SupplierInvoice(
        field("Number"), text.splitlines()[0].strip(),
        datetime.strptime(field("Date"), "%d/%m/%Y").date(),
        datetime.strptime(field("Due Date"), "%d/%m/%Y").date(),
        Decimal(total[1:].replace(",", "")), _CURRENCIES[total[0]], source_file,
    )


def _read_xml(path: Path, source_file: str) -> SupplierInvoice:
    root = ElementTree.parse(path).getroot()
    total = root.find("{*}LegalMonetaryTotal/{*}PayableAmount")
    return SupplierInvoice(
        root.findtext("{*}ID"),
        root.findtext("{*}AccountingSupplierParty/{*}Party/{*}PartyLegalEntity/{*}RegistrationName"),
        date.fromisoformat(root.findtext("{*}IssueDate")), date.fromisoformat(root.findtext("{*}DueDate")),
        Decimal(total.text), total.attrib["currencyID"], source_file,
    )


def load_supplier_invoices(root: Path) -> list[SupplierInvoice]:
    invoices = {}
    readers = {".pdf": _read_pdf, ".xml": _read_xml}
    for path in sorted(root.glob("*/larkhall/bills/**/*")):
        suffix = path.suffix.lower()
        reader = readers.get(suffix)
        if reader is None:
            continue
        invoice = reader(path, path.relative_to(root).as_posix())
        key = (normalize_counterparty(invoice.supplier), invoice.invoice_id)
        previous = invoices.setdefault(key, invoice)
        if (previous.invoice_date, previous.due_date, previous.currency) != (
            invoice.invoice_date, invoice.due_date, invoice.currency,
        ):
            raise ValueError(f"Conflicting copies of {invoice.invoice_id}: {previous.source_file}, {invoice.source_file}")
        if suffix == ".xml":
            invoices[key] = invoice
    return list(invoices.values())


def _pence(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"))


def match_supplier_payments(invoices: list[SupplierInvoice], transactions: pd.DataFrame) -> dict:
    debits = {}
    for row in transactions.itertuples(index=False):
        if row.amount >= 0:
            continue
        name = normalize_counterparty(row.counterparty)
        name = _BANK_NAME_ALIASES.get(name, name)
        currency = getattr(row, "currency", "GBP")
        key = (name, currency, _pence(-Decimal(str(row.amount))))
        debits.setdefault(key, []).append(row)
    for rows in debits.values():
        rows.sort(key=lambda row: (row.date, row.source_file, row.source_row, row.tx_id))

    suppliers = {}
    used = set()
    for invoice in sorted(invoices, key=lambda bill: (bill.invoice_date, bill.invoice_id, bill.source_file)):
        name = normalize_counterparty(invoice.supplier)
        summary = suppliers.setdefault(name, {
            "supplier": invoice.supplier, "matched_count": 0, "average_days_from_due": None,
            "matches": [], "unmatched_invoices": [],
        })
        trace = {
            "invoice_id": invoice.invoice_id, "supplier": invoice.supplier,
            "invoice_date": invoice.invoice_date.isoformat(), "due_date": invoice.due_date.isoformat(),
            "amount": float(invoice.amount), "currency": invoice.currency, "invoice_source_file": invoice.source_file,
        }
        key = (name, invoice.currency, _pence(invoice.amount))
        candidates = [row for row in debits.get(key, []) if row.date.date() >= invoice.invoice_date]
        payment = next((row for row in candidates if row.tx_id not in used), None)
        if payment is not None:
            used.add(payment.tx_id)
            payment_date = payment.date.date()
            summary["matches"].append({
                **trace, "bank_line_id": payment.tx_id, "bank_source_file": payment.source_file,
                "bank_source_row": int(payment.source_row), "payment_date": payment_date.isoformat(),
                "days_from_due": (payment_date - invoice.due_date).days,
            })
        else:
            if candidates:
                reason = "All eligible debits already matched to earlier invoices"
            elif key in debits:
                reason = "Same-supplier exact debits precede the invoice date"
            else:
                reason = "No same-supplier debit in the same currency for the exact amount"
            summary["unmatched_invoices"].append({**trace, "reason": reason})

    for summary in suppliers.values():
        matches = summary["matches"]
        summary["matched_count"] = len(matches)
        if matches:
            summary["average_days_from_due"] = sum(row["days_from_due"] for row in matches) / len(matches)
    return {"suppliers": [suppliers[name] for name in sorted(suppliers)]}
