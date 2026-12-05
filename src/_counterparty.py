import re


INVOICE_SUFFIX = re.compile(r"\s+[a-z]{3}-[0-9]{4}(?:-[0-9]{2,3})?$")


def normalize_counterparty(name: str) -> str:
    return INVOICE_SUFFIX.sub("", " ".join(name.lower().split()))
