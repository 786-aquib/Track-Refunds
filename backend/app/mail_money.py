"""Explicit two-decimal currencies for shadow evaluation only. Never convert."""
import re

UNIT = r"(?:₹|(?<![a-z])(?:inr|rs\.?|aed|dhs?\.?|usd|eur|gbp|sar)(?![a-z])|د\.إ\.?|درهم(?:اً|ا)?|€|£)"
NUMBER = r"(?<![\d.,+-])(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3}|\d+)(?:\.\d{1,2})?(?!\d|[,.]\d)"
CASH = re.compile(rf"({UNIT})\s*({NUMBER})|({NUMBER})\s*({UNIT})",re.I)
MARKER = re.compile(UNIT,re.I)
TRANSLATE = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬","01234567890123456789.,")
CODES = {"₹":"INR","RS":"INR","دإ":"AED","DH":"AED","DHS":"AED","درهم":"AED",
         "درهما":"AED","درهماً":"AED","€":"EUR","£":"GBP"}


def canonical(text):
    return text.translate(TRANSLATE).replace("\u200f","").replace("\u200e","")


def money(text):
    text = canonical(text)
    if re.search(r"(?i)\b(?:CAD|AUD|NZD|SGD|KWD|OMR|BHD|QAR|PKR|JPY|CHF|CNY)\b|[¥₽]|[-−+]\s*(?=\d|AED|INR|USD|₹|€|£)", text):
        return None
    matches = list(CASH.finditer(text))
    if len(matches)!=1 or len(MARKER.findall(text))!=1 or "$" in text:
        return None
    a,b,c,d = matches[0].groups()
    symbol = (a or d).upper().replace(".","")
    code = CODES.get(symbol,symbol)
    whole,_,fraction = (b or c).replace(",","").partition(".")
    if len(whole)>10 or (code!="INR" and re.search(r",\d\d,",(b or c))):
        return None
    minor = int(whole+fraction.ljust(2,"0"))
    return (code,minor) if minor else None
