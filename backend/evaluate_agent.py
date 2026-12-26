"""Run the tool-selection evaluation on fictional records. No database queries."""

import argparse
from datetime import date
from app import agent, insights

CASES = [
    (
        "Compare Amazon and Myntra over the last three months. Who should I follow up with first?",
        {"compare_merchants", "prioritize_overdue_refunds"},
        ["₹1,499", "Myntra", "2026-10"],
    ),
    (
        "Which refunds are overdue and how can I recover them?",
        {"prioritize_overdue_refunds", "generate_recovery_plan"},
        ["trace reference", "₹1,499"],
    ),
    ("How much did I receive last month?", {"analyze_refund_trends"}, ["2026-11"]),
    (
        "Predict when my Amazon refund will arrive.",
        {"predict_refund_arrival"},
        ["2026-12-28"],
    ),
    ("List Amazon refunds above 1000 rupees.", {"get_refunds"}, ["Amazon", "₹1,000"]),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        required=True,
        action="store_true",
        help="Call Gemini using the configured API key. Uses quota.",
    )
    parser.add_argument(
        "--limit", type=int, choices=range(1, len(CASES) + 1), default=len(CASES)
    )
    args = parser.parse_args()
    today = date(2026, 12, 26)
    rows = [insights.describe(r, today) for r in insights.sample(today)]
    passed = 0
    for number, (question, expected, terms) in enumerate(CASES[: args.limit], 1):
        result = agent.run(agent.Ask(question=question, demo=True), rows, today)
        ok = (
            result["via"].startswith("Gemini")
            and expected <= set(result["tools"])
            and all(t in result["text"] for t in terms)
            and "stopped early" not in result["text"]
        )
        print(
            number, "PASS" if ok else "FAIL", result["via"], result["tools"], flush=True
        )
        passed += int(ok)
    print(f"{passed}/{args.limit} live agent scenarios passed")
    if passed != args.limit:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
