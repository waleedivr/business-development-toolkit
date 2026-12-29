#!/usr/bin/env python3
"""Render a Business Model Canvas from a JSON file.

The script reads the nine canvas blocks from JSON, checks which blocks are
still empty, prints the canvas as Markdown and (optionally) draws it as a PNG
image with matplotlib.

Example
-------
    python3 business_model_canvas.py --input examples/canvas_saas.json
    python3 business_model_canvas.py --input examples/canvas_saas.json \
        --markdown out/canvas.md --png out/canvas.png
"""
from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

# (json key, canvas label) in reading order of the classic canvas.
SECTIONS = [
    ("key_partners", "Key Partners"),
    ("key_activities", "Key Activities"),
    ("key_resources", "Key Resources"),
    ("value_propositions", "Value Propositions"),
    ("customer_relationships", "Customer Relationships"),
    ("channels", "Channels"),
    ("customer_segments", "Customer Segments"),
    ("cost_structure", "Cost Structure"),
    ("revenue_streams", "Revenue Streams"),
]

# Blocks that must have at least one entry for the canvas to be usable.
REQUIRED = ["value_propositions", "customer_segments", "revenue_streams"]


def item_text(item) -> str:
    """Turn a canvas entry (string or dict) into one readable line."""
    if isinstance(item, str):
        return item
    if not isinstance(item, dict):
        return str(item)

    name = item.get("name") or item.get("item") or item.get("title") or ""
    details = []
    for key in ("model", "price", "amount", "volume", "type", "note", "description"):
        if key in item and item[key] not in (None, ""):
            value = item[key]
            if key in ("price", "amount") and isinstance(value, (int, float)):
                value = f"{value:,.0f}"
            elif key == "volume" and isinstance(value, (int, float)):
                value = f"{value:,.0f}"
            details.append(f"{key}: {value}")
    if name and details:
        return f"{name} ({', '.join(details)})"
    if name:
        return name
    return ", ".join(f"{k}: {v}" for k, v in item.items())


def normalise(data: dict) -> dict:
    """Return {key: [text, ...]} with every section present."""
    out = {}
    for key, _label in SECTIONS:
        raw = data.get(key) or []
        if isinstance(raw, str):
            raw = [raw]
        out[key] = [item_text(x) for x in raw if str(x).strip()]
    return out


def canvas_markdown(data: dict) -> str:
    name = data.get("name") or "Business Model Canvas"
    blocks = normalise(data)
    lines = [f"# Business Model Canvas - {name}", ""]
    if data.get("description"):
        lines += [data["description"], ""]
    if data.get("date"):
        lines += [f"_Updated: {data['date']}_", ""]

    for key, label in SECTIONS:
        lines.append(f"## {label}")
        if blocks[key]:
            lines += [f"- {text}" for text in blocks[key]]
        else:
            lines.append("_Not filled in yet._")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def money_summary(data: dict) -> dict:
    """Add up declared costs and projected revenue when the JSON carries them."""
    costs = 0.0
    revenue = 0.0
    for item in data.get("cost_structure") or []:
        if isinstance(item, dict) and isinstance(item.get("amount"), (int, float)):
            costs += float(item["amount"])
    for item in data.get("revenue_streams") or []:
        if isinstance(item, dict):
            price = item.get("price")
            volume = item.get("volume", 1)
            if isinstance(price, (int, float)) and isinstance(volume, (int, float)):
                revenue += float(price) * float(volume)
    margin = (revenue - costs) / revenue * 100 if revenue else None
    return {
        "declared_monthly_cost": round(costs, 2),
        "declared_monthly_revenue": round(revenue, 2),
        "declared_gross_margin_pct": round(margin, 1) if margin is not None else None,
    }


def render_png(data: dict, path: Path) -> None:
    """Draw the canvas as a 5x3 grid and save it to `path`."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise SystemExit(
            "matplotlib is required for --png. Install it with "
            "`pip install matplotlib`, or skip --png."
        ) from exc

    blocks = normalise(data)
    name = data.get("name") or "Business Model Canvas"

    fig = plt.figure(figsize=(16, 10), dpi=110)
    fig.patch.set_facecolor("#f6f7f9")
    grid = fig.add_gridspec(
        3, 5, left=0.015, right=0.985, top=0.90, bottom=0.02,
        wspace=0.07, hspace=0.07,
    )
    layout = {
        "key_partners": grid[0:2, 0],
        "key_activities": grid[0, 1],
        "key_resources": grid[1, 1],
        "value_propositions": grid[0:2, 2],
        "customer_relationships": grid[0, 3],
        "channels": grid[1, 3],
        "customer_segments": grid[0:2, 4],
        "cost_structure": grid[2, 0:3],
        "revenue_streams": grid[2, 3:5],
    }
    palette = {
        "key_partners": "#e8f0fe",
        "key_activities": "#e6f4ea",
        "key_resources": "#e6f4ea",
        "value_propositions": "#fff4e5",
        "customer_relationships": "#f3e8fd",
        "channels": "#f3e8fd",
        "customer_segments": "#fde8ea",
        "cost_structure": "#eef1f5",
        "revenue_streams": "#e7f6f1",
    }
    # Only the blocks that span more than one column get a wide text measure.
    wide = {"cost_structure", "revenue_streams"}

    fig.text(0.015, 0.955, name, fontsize=19, fontweight="bold", color="#111827")
    if data.get("description"):
        fig.text(0.015, 0.928, data["description"], fontsize=11, color="#4b5563")

    for key, label in SECTIONS:
        ax = fig.add_subplot(layout[key])
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_facecolor(palette[key])
        for spine in ax.spines.values():
            spine.set_color("#c7ccd4")
            spine.set_linewidth(1.1)
        ax.text(0.035, 0.965, label.upper(), transform=ax.transAxes,
                va="top", ha="left", fontsize=9.5, fontweight="bold", color="#111827")

        width = 74 if key in wide else 26
        body_lines = []
        for text in blocks[key]:
            body_lines.extend(textwrap.wrap(text, width=width) or [""])
            body_lines.append("")
        if body_lines:
            body_lines.pop()          # no blank line after the last entry
        else:
            body_lines = ["(empty)"]
        # Cap the lines so a very full block cannot spill outside its box.
        max_lines = 6 if key in wide else 18
        if len(body_lines) > max_lines:
            body_lines = body_lines[:max_lines - 1] + ["..."]
        ax.text(0.04, 0.885, "\n".join(body_lines), transform=ax.transAxes,
                va="top", ha="left", fontsize=7.4 if key not in wide else 7.8,
                color="#1f2937", linespacing=1.5, clip_on=True)

    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True, type=Path,
                        help="JSON file with the canvas blocks")
    parser.add_argument("--markdown", type=Path, help="write Markdown to this file")
    parser.add_argument("--png", type=Path, help="write a PNG image to this file")
    parser.add_argument("--json", action="store_true",
                        help="print a JSON summary instead of Markdown")
    args = parser.parse_args(argv)

    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"error: input file not found: {args.input}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: {args.input} is not valid JSON ({exc})", file=sys.stderr)
        return 2

    blocks = normalise(data)
    missing = [key for key in REQUIRED if not blocks[key]]
    if missing:
        print("warning: required blocks are empty: " + ", ".join(missing),
              file=sys.stderr)

    summary = {
        "name": data.get("name") or "Business Model Canvas",
        "filled_blocks": sum(1 for key, _ in SECTIONS if blocks[key]),
        "total_blocks": len(SECTIONS),
        "empty_blocks": [label for key, label in SECTIONS if not blocks[key]],
        **money_summary(data),
    }

    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(canvas_markdown(data), encoding="utf-8")
    if args.png:
        render_png(data, args.png)

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        if not args.markdown:
            print(canvas_markdown(data), end="")
        print(
            f"\nBlocks filled: {summary['filled_blocks']}/{summary['total_blocks']}"
            + (f" | empty: {', '.join(summary['empty_blocks'])}"
               if summary["empty_blocks"] else " | no empty blocks"),
            file=sys.stderr,
        )
        if args.markdown:
            print(f"Markdown written to {args.markdown}", file=sys.stderr)
        if args.png:
            print(f"PNG written to {args.png}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
