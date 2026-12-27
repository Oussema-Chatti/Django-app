"""Read the total, date, and shop from a receipt's code or photo.

Everything runs on this server: photos are read by Tesseract and then dropped,
and links found in codes are only parsed, never opened. The result is a
suggestion that the user reviews before saving.
"""

import base64
import binascii
import io
import os
import re
import subprocess
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qs, urlsplit

from django.utils import timezone

from .accounts import open_image

MAX_AMOUNT = Decimal("99999999")
OCR_LANGUAGES = "eng+fra+ara"
OCR_TIMEOUT = 15
OCR_WIDTH = 1500
# Tesseract page layouts.
ROWS, WORDS = "6", "11"

NUMBER = r"\d{1,3}(?:[ .,']\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,3})?"
AMOUNT = re.compile(rf"(?<![\d.,/:-])(?:{NUMBER})(?![\d/:%-]|[.,]\d)")

# Checked in order, so the amount to pay wins over a plain "total".
TOTAL_LABELS = (
    r"net\s*[aà]\s*payer|total\s*t\.?\s*t\.?\s*c|montant\s*t\.?\s*t\.?\s*c|amount\s*due|grand\s*total"
    r"|total\s*due|balance\s*due|[aà]\s*payer|to\s*pay|المبلغ\s*المستحق|الصافي",
    r"\btotal\b|montant|\bamount\b|الإجمالي|الاجمالي|المجموع|المبلغ",
)
NOT_TOTAL = re.compile(
    r"sous[\s-]*total|sub[\s-]*total|\btva\b|\bvat\b|\btax|taxe|remise|discount|"
    r"\bh\.?\s?t\b|articles?\b|\bitems?\b|\bqt[eéy]\b|points?\b|الضريبة|ضريبة|خصم",
    re.IGNORECASE,
)
NOT_PRICE = re.compile(
    r"esp[eè]ces|\bcash\b|rendu|\bchange\b|monnaie|\bt[eé]l|phone|\bsiret\b|\bfax\b|"
    r"\bm\.?f\b|ticket|re[cç]u\s*n|نقد|الباقي|هاتف",
    re.IGNORECASE,
)

# The names are starter categories.
CATEGORY_HINTS = (
    ("Health", r"pharmac|parapharm|clinique|صيدلية"),
    ("Transport", r"station|essence|gasoil|diesel|carburant|\bfuel\b|taxi|parking|péage|محطة|وقود"),
    (
        "Food",
        r"caf[eé]|coffee|cappuc|espresso|restau|pizz|burger|snack|boulang|bakery|p[aâ]tiss|"
        r"grocer|[eé]picerie|supermarch|supermarket|hypermarch|market|carrefour|monoprix|aziza|"
        r"مقهى|قهوة|مطعم|مخبزة|بقالة|سوبر",
    ),
)


class ReceiptUnavailable(Exception):
    """Text recognition is not installed or did not finish."""


def parse_amount(text, decimals=2):
    """Read a printed number, where "." and "," may both mean decimals."""
    text = re.sub(r"[ ']", "", text)
    last = max(text.rfind("."), text.rfind(","))
    if last >= 0:
        fraction = len(text) - last - 1
        separators = len(re.findall(r"[.,]", text))
        same = len(set(re.findall(r"[.,]", text))) == 1
        # 1.234 is a thousand in dollars but 1 and 234 millimes in dinars.
        thousands = fraction == 3 and (decimals < 3 or (separators > 1 and same))
        whole = re.sub(r"[.,]", "", text if thousands else text[:last])
        text = whole if thousands else f"{whole}.{text[last + 1:]}"
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    return amount if 0 < amount <= MAX_AMOUNT else None


def parse_date(text):
    """Find a plausible purchase date. Day comes before month."""
    found = [
        (year, month, day)
        for year, month, day in re.findall(r"(?<!\d)(20\d\d)[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)", text)
    ] + [
        (year if len(year) == 4 else f"20{year}", month, day)
        for day, month, year in re.findall(r"(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](20\d\d|\d\d)(?!\d)", text)
    ]
    today = timezone.localdate()
    for year, month, day in found:
        for candidate in ((month, day), (day, month)):
            try:
                value = date(int(year), int(candidate[0]), int(candidate[1]))
            except ValueError:
                continue
            if today - timedelta(days=3650) < value <= today:
                return value
    return None


def _merchant(lines):
    for line in lines[:6]:
        line = line.strip(" *-_.|=:#~")
        letters = sum(character.isalpha() for character in line)
        if letters >= 3 and letters >= len(line.replace(" ", "")) * 0.7:
            return re.sub(r"\s+", " ", line)[:80]
    return ""


def _category(text):
    for name, pattern in CATEGORY_HINTS:
        if re.search(pattern, text, re.IGNORECASE):
            return name
    return ""


def _result(amount=None, day=None, merchant="", category="", sure=True):
    return {
        "amount": amount,
        "date": day,
        "merchant": merchant,
        "category": category,
        "sure": sure and amount is not None,
    }


def read_text(text, decimals=2):
    """Pick the total out of a receipt's printed text."""
    # Arabic-Indic digits become 0-9, and direction marks are dropped.
    text = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,", "\u200e\u200f\u202a\u202b\u202c"))
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    def amounts(line):
        values = (parse_amount(match, decimals) for match in AMOUNT.findall(line))
        return [value for value in values if value is not None]

    amount = None
    for labels in TOTAL_LABELS:
        candidates = []
        for index, line in enumerate(lines):
            if not re.search(labels, line, re.IGNORECASE) or NOT_TOTAL.search(line):
                continue
            values = amounts(line)
            if not values and index + 1 < len(lines) and re.fullmatch(
                r"[^\w]*(?:[A-Za-z$€£]{1,3}\s*)?[\d ., ]+(?:\s*[A-Za-z$€£]{1,3})?", lines[index + 1]
            ):
                values = amounts(lines[index + 1])
            if values:
                candidates.append(values[-1])
        if candidates:
            amount = max(candidates)
            break
    sure = amount is not None
    if amount is None:
        prices = [
            parse_amount(match, decimals)
            for line in lines
            if not NOT_PRICE.search(line)
            for match in AMOUNT.findall(line)
            if re.search(r"[.,]\d{2,3}$", match)
        ]
        amount = max((value for value in prices if value is not None), default=None)
    return _result(amount, parse_date(text), _merchant(lines), _category(text), sure)


def _saudi_invoice(code):
    """ZATCA e-invoices: base64 of tag, length, value records."""
    try:
        data = base64.b64decode(code, validate=True)
    except (binascii.Error, ValueError):
        return None
    fields = {}
    while len(data) >= 2 and len(data) >= 2 + data[1]:
        fields[data[0]] = data[2 : 2 + data[1]].decode("utf-8", "replace")
        data = data[2 + data[1] :]
    if not {1, 3, 4} <= fields.keys():
        return None
    return _result(
        parse_amount(fields[4]), parse_date(fields[3]), fields[1][:80], _category(fields[1])
    )


def _portuguese_invoice(code):
    fields = dict(part.split(":", 1) for part in code.split("*") if ":" in part)
    if not {"A", "F", "O"} <= fields.keys():
        return None
    return _result(parse_amount(fields["O"]), _compact_date(fields["F"]))


def _compact_date(text):
    return parse_date(re.sub(r"^(\d{4})(\d\d)(\d\d).*", r"\1-\2-\3", text))


def _query_invoice(code):
    """Codes that carry the total as a parameter, usually inside a link."""
    query = urlsplit(code).query or urlsplit(code).fragment.partition("?")[2] or code
    fields = {key.lower(): values[0] for key, values in parse_qs(query).items()}
    # Russia s, Mexico tt, Albania and Montenegro prc.
    amount = fields.get("tt") or fields.get("prc") or (fields.get("s") if "fn" in fields else None)
    if not amount or not re.fullmatch(r"\d+(?:\.\d+)?", amount):
        return None
    value = Decimal(amount).normalize()
    day = _compact_date(fields.get("t") or fields.get("crtd") or "")
    return _result(value if 0 < value <= MAX_AMOUNT else None, day)


def read_code(code, decimals=2):
    """Read a QR code. Most receipt codes hold only a reference, not a price."""
    code = code.strip()
    for reader in (_saudi_invoice, _portuguese_invoice, _query_invoice):
        try:
            result = reader(code)
        except ValueError:
            continue
        if result and result["amount"] is not None:
            return result
    if re.match(r"[a-z][a-z0-9+.-]*://", code, re.IGNORECASE):
        return _result()
    result = read_text(code, decimals)
    return result if result["sure"] else _result()


def _recognize(png, layout):
    try:
        completed = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", OCR_LANGUAGES, "--psm", layout, "--dpi", "300"],
            input=png,
            capture_output=True,
            timeout=OCR_TIMEOUT,
            check=True,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ReceiptUnavailable from exc
    return completed.stdout.decode("utf-8", "replace")


def read_photo(encoded, decimals=2):
    """Read a base64 photo. Raise ValueError if it is not an image."""
    image = open_image(encoded).convert("L")
    if image.width != OCR_WIDTH:
        image = image.resize((OCR_WIDTH, max(1, image.height * OCR_WIDTH // image.width)))
    png = io.BytesIO()
    image.save(png, "PNG", compress_level=1)

    # Whole rows keep each price beside its label. Scattered words read Arabic better.
    rows = read_text(_recognize(png.getvalue(), ROWS), decimals)
    if rows["sure"]:
        return rows
    words = read_text(_recognize(png.getvalue(), WORDS), decimals)
    best, other = (words, rows) if words["sure"] else (rows, words)
    return {key: value or other[key] for key, value in best.items()}
