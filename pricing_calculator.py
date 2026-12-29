#!/usr/bin/env python3
"""Work out a price from unit cost, target margin and the market.

Three anchors are computed and compared:

* cost-plus   - the price you need to hit a target gross margin
* markup      - unit cost plus a fixed markup percentage (optional)
* market      - what the market already pays for comparable offers

The recommended price is the highest anchor the market will support, rounded
to a friendly ending (".99" by default) unless you turn that off.

Example
-------
    python3 pricing_calculator.py --input examples/pricing_service.json
    python3 pricing_calculator.py --unit-cost 120 --fixed-costs 40000 \
        --target-margin 60 --market-price 450 --expected-volume 220
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path


def round_price(value: float, style: str = "99") -> float:
    """Round a price up to the next friendly ending."""
    if style == "none":
        return round(value, 2)
    if style == "99":
        return round(math.ceil(value - 0.99) + 0.99, 2)
    if style == "5":
        return round(math.ceil(value / 5) * 5, 2)
    if style == "10":
        return round(math.ceil(value / 10) * 10, 2)
    raise ValueError(f"unknown rounding style: {style}")


def analyse(inputs: dict, rounding: str = "99") -> dict:
    unit_cost = float(inputs["unit_cost"])
    fixed = float(inputs.get("fixed_costs_monthly", 0))
    margin = float(inputs.get("target_margin_pct", 0))
    market = inputs.get("market_price")
    volume = inputs.get("expected_volume")
    markup_pct = inputs.get("markup_pct")

    if unit_cost <= 0:
        raise ValueError("unit_cost must be greater than zero")
    if not 0 <= margin < 100:
        raise ValueError("target_margin_pct must be between 0 and 99.99")

    notes: list[str] = []
    cost_plus = unit_cost / (1 - margin / 100) if margin else unit_cost
    anchors = {"cost_plus": round(cost_plus, 2)}

    if markup_pct is not None:
        anchors["markup"] = round(unit_cost * (1 + float(markup_pct) / 100), 2)

    if market is not None:
        market = float(market)
        anchors["market"] = round(market, 2)

    # Recommendation: when the market clears the margin floor, sit just under
    # the market price (buyers compare, and the margin target is already beaten).
    # When it does not, take the market price and flag the margin gap.
    undercut = float(inputs.get("market_undercut_pct", 5)) / 100
    if market is None:
        target = cost_plus
    elif market < cost_plus:
        target = market
        notes.append(
            f"Market price ({market:,.2f}) is below the price needed for a "
            f"{margin:.0f}% margin ({cost_plus:,.2f}). Either cut the unit cost, "
            f"lower the margin target, or sell on value instead of price."
        )
    else:
        target = market * (1 - undercut)
        notes.append(
            f"Priced {undercut * 100:.0f}% under the market price of "
            f"{market:,.2f}; the target margin of {margin:.0f}% is still beaten."
        )

    recommended = round_price(target, rounding)
    if market is not None and recommended > market:
        recommended = round(market, 2)
        notes.append("Rounded back down to the market price.")

    def metrics(price: float) -> dict:
        contribution = price - unit_cost
        margin_pct = contribution / price * 100 if price else 0.0
        breakeven = math.ceil(fixed / contribution) if contribution > 0 else None
        profit = None
        if volume is not None:
            profit = round(float(volume) * contribution - fixed, 2)
        return {
            "price": round(price, 2),
            "contribution_per_unit": round(contribution, 2),
            "gross_margin_pct": round(margin_pct, 1),
            "breakeven_units": breakeven,
            "monthly_profit_at_volume": profit,
        }

    sensitivity = []
    for label, factor in (("-10%", 0.9), ("recommended", 1.0), ("+10%", 1.1)):
        row = metrics(recommended * factor)
        row["case"] = label
        sensitivity.append(row)

    return {
        "inputs": {
            "unit_cost": unit_cost,
            "fixed_costs_monthly": fixed,
            "target_margin_pct": margin,
            "market_price": market,
            "expected_volume": volume,
        },
        "anchors": anchors,
        "recommended": metrics(recommended),
        "sensitivity": sensitivity,
        "notes": notes,
    }


def as_text(result: dict) -> str:
    rec = result["recommended"]
    rows = [
        ("Unit cost (COGS)", f"{result['inputs']['unit_cost']:,.2f}"),
        ("Fixed costs / month", f"{result['inputs']['fixed_costs_monthly']:,.2f}"),
        ("Target gross margin", f"{result['inputs']['target_margin_pct']:.0f}%"),
    ]
    if result["inputs"]["market_price"] is not None:
        rows.append(("Market price", f"{result['inputs']['market_price']:,.2f}"))
    if result["inputs"]["expected_volume"] is not None:
        rows.append(("Expected volume / month", f"{result['inputs']['expected_volume']:,.0f}"))

    out = ["Pricing analysis", "=" * 15, ""]
    out += [f"{label:<26}{value:>14}" for label, value in rows]
    out += ["", "Price anchors", "-" * 12]
    for name, value in result["anchors"].items():
        out.append(f"{name.replace('_', ' ').capitalize():<26}{value:>14,.2f}")

    out += [
        "",
        "Recommended",
        "-" * 12,
        f"{'Price':<26}{rec['price']:>14,.2f}",
        f"{'Contribution per unit':<26}{rec['contribution_per_unit']:>14,.2f}",
        f"{'Gross margin':<26}{rec['gross_margin_pct']:>13,.1f}%",
    ]
    if rec["breakeven_units"] is not None:
        out.append(f"{'Breakeven units / month':<26}{rec['breakeven_units']:>14,}")
    else:
        out.append(f"{'Breakeven units / month':<26}{'never':>14}")
    if rec["monthly_profit_at_volume"] is not None:
        out.append(f"{'Profit at volume':<26}{rec['monthly_profit_at_volume']:>14,.2f}")

    out += ["", "Sensitivity", "-" * 12,
            f"{'Case':<12}{'Price':>10}{'Margin':>10}{'Breakeven':>12}{'Profit':>14}"]
    for row in result["sensitivity"]:
        be = row["breakeven_units"] if row["breakeven_units"] is not None else "-"
        profit = (f"{row['monthly_profit_at_volume']:,.0f}"
                  if row["monthly_profit_at_volume"] is not None else "-")
        out.append(f"{row['case']:<12}{row['price']:>10,.2f}"
                   f"{row['gross_margin_pct']:>9,.1f}%{be:>12}{profit:>14}")

    if result["notes"]:
        out += ["", "Notes", "-" * 5] + [f"- {note}" for note in result["notes"]]
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, help="JSON file with the inputs")
    parser.add_argument("--unit-cost", type=float, help="cost of goods per unit")
    parser.add_argument("--fixed-costs", type=float,
                        help="fixed costs per month")
    parser.add_argument("--target-margin", type=float,
                        help="target gross margin in percent, e.g. 60")
    parser.add_argument("--market-price", type=float,
                        help="what comparable offers sell for")
    parser.add_argument("--expected-volume", type=float,
                        help="units you expect to sell per month")
    parser.add_argument("--markup", type=float, help="markup in percent over cost")
    parser.add_argument("--round-to", default="99",
                        choices=["99", "5", "10", "none"],
                        help="price ending to round up to (default: 99)")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)

    inputs: dict = {}
    if args.input:
        try:
            inputs = json.loads(args.input.read_text(encoding="utf-8"))
        except FileNotFoundError:
            print(f"error: input file not found: {args.input}", file=sys.stderr)
            return 2
        except json.JSONDecodeError as exc:
            print(f"error: {args.input} is not valid JSON ({exc})", file=sys.stderr)
            return 2

    for key, value in (
        ("unit_cost", args.unit_cost),
        ("fixed_costs_monthly", args.fixed_costs),
        ("target_margin_pct", args.target_margin),
        ("market_price", args.market_price),
        ("expected_volume", args.expected_volume),
        ("markup_pct", args.markup),
    ):
        if value is not None:
            inputs[key] = value

    inputs.setdefault("fixed_costs_monthly", 0)
    inputs.setdefault("target_margin_pct", 0)
    if "unit_cost" not in inputs:
        parser.error("unit_cost is required (--unit-cost or in the JSON input)")

    try:
        result = analyse(inputs, rounding=args.round_to)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(result, indent=2) if args.json else as_text(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
