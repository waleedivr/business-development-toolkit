# Business Development Toolkit

Python tools and Markdown templates for the decisions a new business or a new
product line needs before money is spent: how the model works, what to charge,
how big the market is, and whether the project is worth doing.

Every script runs on the standard library. The only optional dependency is
matplotlib, used when you want the Business Model Canvas as a PNG image.

## What is inside

| File | What it does |
| --- | --- |
| `business_model_canvas.py` | Turns a JSON description of a business into a Markdown canvas and a PNG canvas image |
| `pricing_calculator.py` | Prices a product from unit cost, target margin and market price, with break-even and sensitivity |
| `market_sizing.py` | Bottom-up TAM / SAM / SOM with the filters behind each step, a 3-year ramp and sensitivity |
| `templates/business-model-canvas.md` | Worksheet for the nine canvas blocks, with the questions that fill them |
| `templates/market-analysis.md` | Market analysis worksheet: demand evidence, competitors, positioning, risks |
| `templates/pitch-deck.md` | Twelve-slide pitch deck outline with what belongs on each slide |
| `templates/feasibility-study.md` | Feasibility study with a scored go / no-go decision |
| `examples/` | Ready-to-run JSON inputs for the three scripts |
| `tests/` | Unit tests for the pricing and market-sizing maths |

## Install

```bash
git clone https://github.com/waleedivr/business-development-toolkit.git
cd business-development-toolkit

# optional: only needed for --png
pip install -r requirements.txt
```

Python 3.8 or newer. Nothing else to configure.

## 1. Business Model Canvas

`business_model_canvas.py` reads a JSON file with the nine canvas blocks and
prints the canvas as Markdown. Add `--markdown` to save it and `--png` to draw
the classic canvas layout as an image.

```bash
python3 business_model_canvas.py --input examples/canvas_saas.json
python3 business_model_canvas.py --input examples/canvas_saas.json \
    --markdown out/canvas.md --png out/canvas.png
```

The JSON accepts a list of strings for most blocks, and a list of objects for
cost and revenue lines so the script can total them:

```json
{
  "name": "Nile Ops",
  "customer_segments": ["Facilities companies with 10-100 technicians"],
  "revenue_streams": [
    {"name": "Monthly subscription", "model": "per seat", "price": 350, "volume": 340},
    {"name": "Implementation", "model": "fixed fee", "price": 15000, "volume": 2}
  ],
  "cost_structure": [
    {"name": "Salaries", "type": "fixed", "amount": 85000},
    {"name": "Hosting", "type": "variable", "amount": 8000}
  ]
}
```

Output (Markdown, first lines):

```markdown
# Business Model Canvas - Nile Ops

Field-service management SaaS for Egyptian SMEs (10-200 staff)

## Key Partners
- Cloud hosting provider
- Accounting-software vendors for invoice integration
- Resellers with existing SME books
```

`--json` prints a summary instead, including how many blocks are filled and the
declared monthly cost, revenue and gross margin:

```json
{
  "name": "Nile Ops",
  "filled_blocks": 9,
  "total_blocks": 9,
  "empty_blocks": [],
  "declared_monthly_cost": 105000.0,
  "declared_monthly_revenue": 149000.0,
  "declared_gross_margin_pct": 29.5
}
```

Empty blocks are reported, not hidden: `value_propositions`,
`customer_segments` and `revenue_streams` are required, and the script warns on
stderr when one of them is missing.

## 2. Pricing calculator

```bash
python3 pricing_calculator.py --input examples/pricing_service.json
python3 pricing_calculator.py --unit-cost 120 --fixed-costs 40000 \
    --target-margin 65 --market-price 450 --expected-volume 220
```

It computes three anchors, then recommends a price:

- **cost plus** - the price that hits your target gross margin
- **markup** - unit cost plus a markup percentage (when you supply one)
- **market** - what buyers already pay for comparable offers

When the market price clears your margin floor, the recommendation sits 5%
under the market price (change it with `market_undercut_pct` in the JSON or
`--round-to` for the ending). When the market price is below the floor, the
market price is used and the gap is flagged.

```text
Pricing analysis
===============

Unit cost (COGS)                  120.00
Fixed costs / month            40,000.00
Target gross margin                  65%
Market price                      450.00
Expected volume / month              220

Price anchors
------------
Cost plus                         342.86
Markup                            300.00
Market                            450.00

Recommended
------------
Price                             427.99
Contribution per unit             307.99
Gross margin                       72.0%
Breakeven units / month              130
Profit at volume               27,757.80

Sensitivity
------------
Case             Price    Margin   Breakeven        Profit
-10%            385.19     68.8%         151        18,342
recommended     427.99     72.0%         130        27,758
+10%            470.79     74.5%         115        37,174
```

`--json` returns the same numbers as an object, which is convenient when the
output feeds a spreadsheet or a proposal.

## 3. Market sizing

```bash
python3 market_sizing.py --input examples/market_sizing.json
python3 market_sizing.py --input examples/market_sizing.json --markdown out/market.md
```

The JSON holds the TAM base, the filters that cut it down to SAM, and the share
you expect to win:

```json
{
  "market": {"currency": "EGP"},
  "tam": {"total_customers": 420000, "annual_spend_per_customer": 9000},
  "sam_filters": [
    {"name": "Companies with 10+ staff", "share": 0.22},
    {"name": "Already paying for business software", "share": 0.35},
    {"name": "Within Cairo, Giza and Alexandria", "share": 0.58}
  ],
  "som": {"obtainable_share": 0.04, "years": 3, "annual_growth": 0.15}
}
```

```text
Step                                     Share    Customers      Annual value
TAM - every possible buyer              100.0%      420,000 3,780,000,000 EGP
Companies with 10+ staff                 22.0%       92,400   831,600,000 EGP
Already paying for business software     35.0%       32,340   291,060,000 EGP
Within Cairo, Giza and Alexandria        58.0%       18,757   168,814,800 EGP

TAM  3,780,000,000 EGP
SAM  168,814,800 EGP  (4.47% of TAM)
SOM  10,269,848 EGP  (4.0% of SAM)
```

Every filter is printed with its share, so anyone reviewing the plan can argue
with an assumption instead of with a total. The sensitivity table shows the
obtainable share at half and double your estimate.

## Templates

The four templates in `templates/` are worksheets, not brochures. Each one
leaves the numbers and the evidence to you, and each ends with a decision:
which block is weakest, which assumption decides the plan, whether to go ahead.

| Template | Use it when |
| --- | --- |
| `business-model-canvas.md` | Starting a business, or reworking how an existing one makes money |
| `market-analysis.md` | You need to defend a market size or a price to an investor or a bank |
| `pitch-deck.md` | Preparing a funding conversation |
| `feasibility-study.md` | Deciding whether a new project or product line should start at all |

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests cover the price maths (margin, break-even, market capping), the
rounding rules and the TAM / SAM / SOM arithmetic, including the error cases.

## Project structure

```text
business-development-toolkit/
├── business_model_canvas.py
├── pricing_calculator.py
├── market_sizing.py
├── requirements.txt
├── examples/
│   ├── canvas_saas.json
│   ├── market_sizing.json
│   └── pricing_service.json
├── templates/
│   ├── business-model-canvas.md
│   ├── feasibility-study.md
│   ├── market-analysis.md
│   └── pitch-deck.md
├── tests/
│   └── test_calculators.py
├── LICENSE
└── README.md
```

## License

MIT. Use it, change it, ship it.
