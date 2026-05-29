#!/usr/bin/env python3
"""TWSE stock volume, turnover rate, and money-strength query logic."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import urllib.parse
import urllib.request


TWSE_STOCK_DAY_URL = "https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY"
TWSE_COMPANY_PROFILE_URL = "https://openapi.twse.com.tw/v1/opendata/t187ap03_L"

FIELD_COMPANY_ID = "\u516c\u53f8\u4ee3\u865f"
FIELD_COMPANY_SHORT_NAME = "\u516c\u53f8\u7c21\u7a31"
FIELD_COMPANY_NAME = "\u516c\u53f8\u540d\u7a31"
FIELD_ISSUED_SHARES = "\u5df2\u767c\u884c\u666e\u901a\u80a1\u6578\u6216TDR\u539f\u80a1\u767c\u884c\u80a1\u6578"
FIELD_ISSUED_SHARES_ALT = "\u5df2\u767c\u884c\u666e\u901a\u80a1\u6578\u6216TDR\u539f\u767c\u884c\u80a1\u6578"
FIELD_CAPITAL = "\u5be6\u6536\u8cc7\u672c\u984d"
FIELD_PAR_VALUE = "\u666e\u901a\u80a1\u6bcf\u80a1\u9762\u984d"


def parse_int(value: object) -> int:
    text = str(value).replace(",", "").replace(" ", "").strip()
    if not text or text in {"-", "--", "None"}:
        raise ValueError("missing numeric value")
    return int(float(text))


def roc_to_date(value: str) -> dt.date:
    year, month, day = (int(part) for part in value.split("/"))
    return dt.date(year + 1911, month, day)


def add_months(date_value: dt.date, months: int) -> dt.date:
    month_index = date_value.year * 12 + date_value.month - 1 + months
    year = month_index // 12
    month = month_index % 12 + 1
    return dt.date(year, month, 1)


def request_json(url: str) -> object:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return json.loads(response.read().decode(charset))


def fetch_month(stock_no: str, date_value: dt.date) -> list[dict]:
    query = urllib.parse.urlencode(
        {
            "date": date_value.strftime("%Y%m%d"),
            "stockNo": stock_no,
            "response": "json",
        }
    )
    payload = request_json(f"{TWSE_STOCK_DAY_URL}?{query}")
    if not isinstance(payload, dict) or payload.get("stat") != "OK":
        message = payload.get("stat") if isinstance(payload, dict) else "TWSE query failed"
        raise RuntimeError(message)

    records = []
    for row in payload.get("data") or []:
        try:
            shares = parse_int(row[1])
            records.append(
                {
                    "date": roc_to_date(row[0]),
                    "shares": shares,
                    "lots": shares / 1000,
                    "amount": parse_int(row[2]),
                    "open": row[3],
                    "high": row[4],
                    "low": row[5],
                    "close": row[6],
                }
            )
        except (ValueError, IndexError):
            continue
    return records


def fetch_recent_trading_days(stock_no: str, days: int = 5) -> list[dict]:
    today = dt.date.today()
    records_by_date: dict[dt.date, dict] = {}

    for offset in range(0, -7, -1):
        month_date = add_months(today, offset)
        for record in fetch_month(stock_no, month_date):
            if record["date"] <= today:
                records_by_date[record["date"]] = record
        if len(records_by_date) >= days:
            break

    records = sorted(records_by_date.values(), key=lambda item: item["date"], reverse=True)
    if len(records) < days:
        raise LookupError(f"{stock_no} only has {len(records)} recent trading records from TWSE.")
    return records[:days]


def extract_issued_shares(row: dict) -> int:
    preferred_keys = [
        FIELD_ISSUED_SHARES,
        FIELD_ISSUED_SHARES_ALT,
        f"{FIELD_ISSUED_SHARES_ALT}(\u80a1)",
    ]
    for key in preferred_keys:
        if key in row:
            return parse_int(row[key])

    for key, value in row.items():
        if FIELD_ISSUED_SHARES_ALT in key or "TDR" in key:
            return parse_int(value)

    capital = None
    par_value = None
    for key, value in row.items():
        if FIELD_CAPITAL in key:
            capital = parse_int(value)
        if FIELD_PAR_VALUE in key:
            par_value = parse_int(value)

    if capital and par_value:
        return capital // par_value
    raise LookupError("TWSE company profile did not include issued shares.")


def fetch_company_profile(stock_no: str) -> dict:
    payload = request_json(TWSE_COMPANY_PROFILE_URL)
    if not isinstance(payload, list):
        raise RuntimeError("TWSE company profile response was not a list.")

    for row in payload:
        if str(row.get(FIELD_COMPANY_ID, "")).strip() == stock_no:
            issued_shares = extract_issued_shares(row)
            return {
                "stock_no": stock_no,
                "name": row.get(FIELD_COMPANY_SHORT_NAME) or row.get(FIELD_COMPANY_NAME) or "",
                "issued_shares": issued_shares,
            }
    raise LookupError(f"{stock_no} was not found in TWSE listed company profiles.")


def analyze(stock_no: str) -> dict:
    profile = fetch_company_profile(stock_no)
    records = fetch_recent_trading_days(stock_no, 5)
    avg_amount = sum(item["amount"] for item in records) / len(records)

    for record in records:
        record["turnover_rate"] = record["shares"] / profile["issued_shares"] * 100
        record["money_strength"] = record["amount"] / avg_amount * 100 if avg_amount else 0

    return {
        "profile": profile,
        "records": records,
        "avg_turnover_rate": sum(item["turnover_rate"] for item in records) / len(records),
        "avg_amount": avg_amount,
        "formula": {
            "turnover_rate": "trading shares / issued common shares * 100",
            "money_strength": "daily trading amount / 5-day average trading amount * 100",
        },
    }


def to_api_response(result: dict) -> dict:
    profile = result["profile"]
    return {
        "stock_no": profile["stock_no"],
        "stock_name": profile["name"],
        "issued_shares": profile["issued_shares"],
        "average_turnover_rate_5d_percent": round(result["avg_turnover_rate"], 6),
        "average_trading_amount_5d_twd": round(result["avg_amount"]),
        "formula": result["formula"],
        "records": [
            {
                "date": record["date"].isoformat(),
                "trading_shares": record["shares"],
                "trading_lots": round(record["lots"], 3),
                "trading_amount_twd": record["amount"],
                "turnover_rate_percent": round(record["turnover_rate"], 6),
                "money_strength": round(record["money_strength"], 4),
                "open": record["open"],
                "high": record["high"],
                "low": record["low"],
                "close": record["close"],
            }
            for record in result["records"]
        ],
    }


def fmt_number(value: float, digits: int = 0) -> str:
    return f"{value:,.{digits}f}"


def print_report(result: dict) -> None:
    profile = result["profile"]
    print(f"Stock: {profile['stock_no']} {profile['name']}")
    print(f"Issued common shares: {profile['issued_shares']:,}")
    print(f"5-day average turnover rate: {result['avg_turnover_rate']:.4f}%")
    print(f"5-day average trading amount: {fmt_number(result['avg_amount'])} TWD")
    print()
    print("Date         Trading shares   Trading lots   Turnover    Money str.   Close")
    print("-------------------------------------------------------------------------")
    for record in result["records"]:
        print(
            f"{record['date']:%Y-%m-%d}  "
            f"{record['shares']:>14,}  "
            f"{record['lots']:>12,.0f}  "
            f"{record['turnover_rate']:>8.4f}%  "
            f"{record['money_strength']:>10.2f}  "
            f"{record['close']:>8}"
        )
    print()
    print("Money strength = daily trading amount / 5-day average trading amount * 100")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Query TWSE 5-day volume, turnover rate, and money strength."
    )
    parser.add_argument("stock_no", nargs="?", help="Stock code, for example 2330")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        stock_no = args.stock_no or input("Stock code: ")
        print_report(analyze(stock_no.strip()))
    except Exception as exc:
        print(f"Query failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
