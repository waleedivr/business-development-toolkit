#!/usr/bin/env python3
"""Size a market bottom-up: TAM, then SAM, then SOM.

TAM (total addressable market) is every customer who could ever buy the offer.
SAM (serviceable addressable market) is the part you can actually reach, after
the filters that exclude customers you cannot serve. SOM (serviceable
obtainable market) is the slice you can realistically win in a few years.

Example
-------
    python3 market_sizing.py --input examples/market_sizing.json
    python3 market_sizing.py --input examples/market_sizing.json --markdown out/market.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _filters(data: dict) -> list[tuple[str, float]]:
    out = []
    for item in data.get("sam_filters") or []:
        name = item.get("name") or "filter"
        share = float(item.get("share", 1))
        if not 0 < share <= 1:
            raise ValueError(f"filter '{name}' share must be between 0 and 1")
        out.append((name, share))
    return out


def compute(data: dict) -> dict:
    market = data.get("market") or {}
    currency = market.get("currency", "")
    tam = data.get("tam") or {}
    customers = float(tam.get("total_customers", 0))
    spend = float(tam.get("annual_spend_per_customer", 0))
    if customers <= 0 or spend <= 0:
        raise ValueError("tam.total_customers and tam.annual_spend_per_customer "
                         "must both be greater than zero")

    tam_value = customers * spend
    steps = [{"name": "TAM - every possible buyer", "share": 1.0,
              "customers": customers, "annual_value": tam_value}]

    remaining = 1.0
    for name, share in _filters(data):
        remaining *= share
        steps.append({
            "name": name,
            "share": share,
            "customers": customers * remaining,
            "annual_value": tam_value * remaining,
        })

    sam_customers = customers * remaining
    sam_value = tam_value * remaining

    som = data.get("som") or {}
    share = float(som.get("obtainable_share", 0.01))
    years = int(som.get("years", 3))
    growth = float(som.get("annual_growth", 0.0))
    if not 0 < share <= 1:
        raise ValueError("som.obtainable_share must be between 0 and 1")

    ramp = []
    for year in range(1, years + 1):
        share_now = share * year / years          # linear ramp to the target share
        market_now = sam_value * (1 + growth) ** year
        ramp.append({
            "year": year,
            "share_pct": round(share_now * 100, 2),
            "customers": round(sam_customers * (1 + growth) ** year * share_now),
            "annual_value": round(market_now * share_now, 2),
        })

    sensitivity = [
        {"share_pct": round(share * factor * 100, 2),
         "annual_value": round(sam_value * share * factor, 2)}
        for factor in (0.5, 0.75, 1.0, 1.5, 2.0)
    ]

    return {
        "currency": currency,
        "tam": {"customers": customers, "annual_value": round(tam_value, 2)},
        "sam": {"customers": round(sam_customers), "annual_value": round(sam_value, 2),
                "reach_pct": round(remaining * 100, 2)},
        "som": {"share_pct": round(share * 100, 2),
                "customers": ramp[-1]["customers"],
                "annual_value": ramp[-1]["annual_value"]},
        "steps": steps,
        "ramp": ramp,
        "sensitivity": sensitivity,
    }


def as_text(result: dict) -> str:
    cur = result["currency"]
    def money(v: float) -> str:
        return f"{v:,.0f} {cur}".strip()

    out = ["Market sizing", "=" * 13, "",
           f"{'Step':<38}{'Share':>8}{'Customers':>13}{'Annual value':>18}"]
    for step in result["steps"]:
        out.append(f"{step['name'][:37]:<38}{step['share']*100:>7,.1f}%"
                   f"{step['customers']:>13,.0f}{money(step['annual_value']):>18}")
    out += ["",
            f"TAM  {money(result['tam']['annual_value'])}",
            f"SAM  {money(result['sam']['annual_value'])}"
            f"  ({result['sam']['reach_pct']}% of TAM)",
            f"SOM  {money(result['som']['annual_value'])}"
            f"  ({result['som']['share_pct']}% of SAM)", ""]
    out += ["Year-by-year ramp", "-" * 17,
            f"{'Year':<6}{'Share':>8}{'Customers':>13}{'Annual value':>18}"]
    for row in result["ramp"]:
        out.append(f"{row['year']:<6}{row['share_pct']:>7,.2f}%"
                   f"{row['customers']:>13,.0f}{money(row['annual_value']):>18}")
    out += ["", "Sensitivity on the obtainable share", "-" * 33,
            f"{'Share':>8}{'Annual value':>18}"]
    for row in result["sensitivity"]:
        out.append(f"{row['share_pct']:>7,.2f}%{money(row['annual_value']):>18}")
    return "\n".join(out)


def as_markdown(result: dict) -> str:
    cur = result["currency"]
    lines = ["# Market sizing", "",
             "## TAM to SAM to SOM", "",
             "| Step | Share kept | Customers | Annual value |",
             "| --- | --- | --- | --- |"]
    for step in result["steps"]:
        lines.append(f"| {step['name']} | {step['share']*100:,.1f}% | "
                     f"{step['customers']:,.0f} | {step['annual_value']:,.0f} {cur} |")
    lines += ["",
              f"**TAM** {result['tam']['annual_value']:,.0f} {cur}  ",
              f"**SAM** {result['sam']['annual_value']:,.0f} {cur} "
              f"({result['sam']['reach_pct']}% of TAM)  ",
              f"**SOM** {result['som']['annual_value']:,.0f} {cur} "
              f"({result['som']['share_pct']}% of SAM)", "",
              "## Ramp to the obtainable share", "",
              "| Year | Share | Customers | Annual value |",
              "| --- | --- | --- | --- |"]
    for row in result["ramp"]:
        lines.append(f"| {row['year']} | {row['share_pct']:.2f}% | "
                     f"{row['customers']:,.0f} | {row['annual_value']:,.0f} {cur} |")
    lines += ["", "## Sensitivity", "",
              "| Obtainable share | Annual value |", "| --- | --- |"]
    for row in result["sensitivity"]:
        lines.append(f"| {row['share_pct']:.2f}% | {row['annual_value']:,.0f} {cur} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True, type=Path,
                        help="JSON file with tam, sam_filters and som")
    parser.add_argument("--markdown", type=Path, help="write a Markdown report")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)

    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"error: input file not found: {args.input}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: {args.input} is not valid JSON ({exc})", file=sys.stderr)
        return 2

    try:
        result = compute(data)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(as_markdown(result), encoding="utf-8")
        print(f"Markdown written to {args.markdown}", file=sys.stderr)
    print(json.dumps(result, indent=2) if args.json else as_text(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
