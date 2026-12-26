"""Isolated PDF reader. Input and output are in memory, never in command arguments."""

import io
import re
import json
import sys
from datetime import datetime
from decimal import Decimal
from pypdf import PdfReader, PdfWriter
import pdfplumber

HEADERS = {
    "date": {
        "date",
        "txndate",
        "transactiondate",
        "postedon",
        "postingdate",
        "trandate",
    },
    "description": {
        "description",
        "narration",
        "particulars",
        "remarks",
        "transactionremarks",
        "transactiondetails",
        "details",
    },
    "ref": {
        "reference",
        "refno",
        "referenceno",
        "utr",
        "transactionid",
        "bankreference",
        "chqrefno",
        "chequerefno",
        "chqno",
        "refnumber",
        "utrno",
    },
    "credit": {
        "credit",
        "creditamount",
        "deposit",
        "depositamt",
        "depositamount",
        "creditamt",
        "creditrs",
        "depositinr",
    },
    "amount": {"amount", "amountrs", "amt"},
    "type": {"type", "direction", "drcr", "crdr", "transactiontype"},
}


class Problem(Exception):
    pass


def columns(row):
    cols = {}
    for i, label in enumerate(row):
        word = re.sub("[^a-z]", "", (label or "").lower()).removesuffix("inr")
        for key, aliases in HEADERS.items():
            if word in aliases:
                if key in cols:
                    return None
                cols[key] = i
    if {"date", "description", "ref"} <= cols.keys() and (
        "credit" in cols or {"amount", "type"} <= cols.keys()
    ):
        return cols


def aligned(page):
    # Group words into physical lines and assign each word by header position.
    lines = []
    for word in sorted(page.extract_words(), key=lambda w: w["top"]):
        if not lines or word["top"] - lines[-1][0]["top"] > 3:
            lines.append([])
        lines[-1].append(word)
    starts = None
    for line in lines:
        line.sort(key=lambda w: w["x0"])
        groups = []
        for w in line:
            if not groups or w["x0"] - groups[-1][-1]["x1"] > 8:
                groups.append([])
            groups[-1].append(w)
        labels = [" ".join(w["text"] for w in g) for g in groups]
        if columns(labels):
            starts = [g[0]["x0"] - 3 for g in groups]
            yield labels
        elif starts:
            row = [""] * len(starts)
            for w in line:
                i = max(0, sum(x <= w["x0"] for x in starts) - 1)
                row[i] = (row[i] + " " + w["text"]).strip()
            yield row


def posted(value):
    for fmt in (
        "%d/%m/%Y",
        "%d/%m/%y",
        "%d-%m-%Y",
        "%d-%m-%y",
        "%Y-%m-%d",
        "%d %b %Y",
        "%d-%b-%Y",
        "%d %B %Y",
        "%d/%b/%Y",
    ):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError()


def parse(raw, password):
    reader = PdfReader(io.BytesIO(raw))
    if reader.is_encrypted and not reader.decrypt(password):
        raise Problem(
            "Password required or incorrect. Enter the PDF password and retry."
        )
    if not 1 <= len(reader.pages) <= 40:
        raise Problem("Use a statement with 1–40 pages.")
    if reader.is_encrypted:
        output = io.BytesIO()
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        writer.write(output)
        raw = output.getvalue()
    entries = {}
    skipped = duplicates = invalid = 0
    unsupported = []
    with pdfplumber.open(io.BytesIO(raw)) as doc:
        for num, page in enumerate(doc.pages, 1):
            tables = [
                t for t in page.extract_tables() if any(columns(row) for row in t)
            ]
            found = False
            for table in tables or [aligned(page)]:
                cols = None
                for row in table:
                    header = columns(row)
                    if header:
                        cols = header
                        found = True
                        continue
                    if not cols:
                        continue

                    def cell(name):
                        return " ".join((row[cols[name]] or "").split())

                    try:
                        if not cell("date") and not cell("ref"):
                            continue
                        if "credit" not in cols:
                            kind = cell("type").upper()
                            if kind in ("DR", "D", "DEBIT"):
                                skipped += 1
                                continue
                            if kind not in ("CR", "C", "CREDIT"):
                                raise ValueError()
                        amount = cell("credit" if "credit" in cols else "amount")
                        if amount in ("", "-", "—"):
                            skipped += 1
                            continue
                        amount = re.sub(
                            r"^(?:₹|INR|Rs\.?)\s*|\s*CR$", "", amount, flags=re.I
                        )
                        if not re.fullmatch(
                            r"(?:\d+|\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?",
                            amount,
                        ):
                            raise ValueError()
                        paise = int(Decimal(amount.replace(",", "")) * 100)
                        if not paise:
                            skipped += 1
                            continue
                        ref = cell("ref").upper()
                        if (
                            not 1 <= len(ref) <= 120
                            or re.fullmatch(r"NA|N/A|0+|-+", ref)
                            or paise > 9007199254740991
                        ):
                            raise ValueError()
                        entry = dict(
                            bank_reference=ref,
                            posted_on=posted(cell("date")),
                            amount_paise=paise,
                            description=cell("description")[:512],
                        )
                        if ref in entries:
                            if entries[ref] != entry:
                                raise Problem(
                                    "Conflicting bank references. Check the statement or use CSV."
                                )
                            duplicates += 1
                        else:
                            entries[ref] = entry
                        if len(entries) > 500:
                            raise Problem(
                                "Choose a shorter statement with up to 500 credits."
                            )
                    except (IndexError, ValueError):
                        invalid += 1
            if not found:
                unsupported.append(num)
            page.close()
        if len(unsupported) == len(doc.pages):
            raise Problem(
                "No readable transaction table. Use a text PDF with dates, descriptions, bank references and credits, or export CSV."
            )
    return dict(
        entries=list(entries.values()),
        skipped=skipped,
        duplicates=duplicates,
        invalid=invalid,
        unsupported=unsupported,
    )


if __name__ == "__main__":
    import resource

    resource.setrlimit(resource.RLIMIT_CPU, (18, 20))
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
    try:
        password = json.loads(sys.stdin.buffer.readline())
        result = parse(sys.stdin.buffer.read(), password)
    except Problem as error:
        result = {"error": str(error)}
    except Exception:
        result = {
            "error": "Could not read this PDF. Check its password and format, or export CSV."
        }
    print(json.dumps(result))
