"""The arithmetic: reading typed amounts, converting currencies, explaining changes."""

import calendar
import re
from datetime import date, timedelta

import requests

CURRENCIES = ["USD", "SGD", "INR"]
SYMBOLS = {"USD": "$", "SGD": "S$", "INR": "₹"}
OWE = "Money I owe"
TYPES = ["Bank account", "Cash", "Investment", OWE, "Money owed to me"]


# ---- months ----

def month_end(month):
    year, number = map(int, month.split("-"))
    return date(year, number, calendar.monthrange(year, number)[1])


def month_name(month):
    return month_end(month).strftime("%B %Y")


# ---- typed amounts ----

def parse_amount(text):
    """Turn text copied from a bank's website, like '₹ 1,23,456.78', into a number.

    Blank gives None. Anything unclear raises ValueError rather than guessing."""
    cleaned = re.sub(r"\s", "", text or "")
    if not cleaned:
        return None
    cleaned = cleaned.replace("−", "-")
    cleaned = re.sub(r"(?i)^(-?)(US\$|S\$|\$|₹|Rs\.?|USD|SGD|INR)(-?)", r"\1\3", cleaned)
    cleaned = re.sub(r"(?i)(USD|SGD|INR)$", "", cleaned)
    if not re.fullmatch(r"-?(\d+|\d{1,3}(,\d{2,3})*,\d{3})(\.\d*)?|-?\.\d+", cleaned):
        raise ValueError(text)
    return float(cleaned.replace(",", ""))


def format_amount(amount, currency, decimals=0):
    """1234567 becomes $1,234,567 in USD and ₹12,34,567 in INR."""
    amount = round(amount, decimals)
    digits = f"{abs(amount):,.{decimals}f}"
    if currency == "INR":
        whole, dot, cents = f"{abs(amount):.{decimals}f}".partition(".")
        head, tail = whole[:-3], whole[-3:]
        head = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head)
        digits = (head + "," if head else "") + tail + dot + cents
    return ("-" if amount < 0 else "") + SYMBOLS[currency] + digits


# ---- exchange rates ----

def fetch_rates(month, today):
    """Look up the last rates published by the end of the month.

    Returns ({'USD': 1.0, 'SGD': ..., 'INR': ...}, day the rates are from)."""
    end = min(month_end(month), today)
    response = requests.get(
        "https://api.frankfurter.dev/v2/rates",
        params={"base": "USD", "quotes": ",".join(c for c in CURRENCIES if c != "USD"),
                "from": str(end - timedelta(days=7)), "to": str(end)},
        timeout=8)
    response.raise_for_status()
    latest = {}
    for row in sorted(response.json(), key=lambda r: r["date"]):
        if row["date"] <= str(end):
            latest[row["quote"]] = row
    days = [latest[c]["date"] for c in CURRENCIES if c != "USD"]
    return {"USD": 1.0} | {c: float(latest[c]["rate"]) for c in CURRENCIES if c != "USD"}, min(days)


def convert(amount, currency, into, per_usd):
    return amount / per_usd[currency] * per_usd[into]


# ---- totals ----

def by_currency(rows):
    """{'USD': {'have': ..., 'owe': ..., 'net': ...}, ...}"""
    result = {c: {"have": 0.0, "owe": 0.0, "net": 0.0} for c in CURRENCIES}
    for row in rows:
        side = "owe" if row["type"] == OWE else "have"
        result[row["currency"]][side] += row["amount"]
    for sums in result.values():
        sums["net"] = sums["have"] - sums["owe"]
    return result


def total(rows, into, per_usd, which="net"):
    return sum(convert(sums[which], c, into, per_usd) for c, sums in by_currency(rows).items())


def explain_change(before, after, rates_before, rates_after, into):
    """Split the change in your total into (money moved, exchange rates).

    Exchange rates: last month's money, revalued at this month's rates.
    Money moved: everything else, also at this month's rates. The two add up exactly."""
    old, new = by_currency(before), by_currency(after)
    moved = rates = 0.0
    for c in CURRENCIES:
        rate_before = convert(1, c, into, rates_before)
        rate_after = convert(1, c, into, rates_after)
        moved += (new[c]["net"] - old[c]["net"]) * rate_after
        rates += old[c]["net"] * (rate_after - rate_before)
    return moved, rates
