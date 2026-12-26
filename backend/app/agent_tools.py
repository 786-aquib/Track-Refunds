"""Read-only tools over one authenticated ledger snapshot."""

from decimal import Decimal
from typing import Literal

from pydantic import Field

from app import ledger
from app.insights import analyze, cash, key, month

TOOLS = {
    "get_refunds": "List refunds, balances, amounts received, or a filtered summary.",
    "compare_merchants": "Compare merchant balances, processing times and on-time rates. Pass all requested merchants together.",
    "analyze_refund_trends": "Compare monthly additions and net credits by posting date. Use for money recovered in a period.",
    "predict_refund_arrival": "Estimate arrival windows and delay risk for open refunds.",
    "prioritize_overdue_refunds": "Identify whom to follow up with first, by oldest deadline then largest balance.",
    "generate_recovery_plan": "Prepare steps for the highest-priority overdue refund, without sending a message.",
}


class Filters(ledger.Input):
    merchants: list[str] = Field(default_factory=list, max_length=5)
    months: int = Field(default=0, ge=0, le=12, strict=True)
    last_month: bool = False
    status: Literal["all", "open", "settled", "partial", "overdue"] = "all"
    above: Decimal | None = Field(
        default=None, ge=0, le=90071992547409, decimal_places=2
    )
    below: Decimal | None = Field(
        default=None, ge=0, le=90071992547409, decimal_places=2
    )


def summary(r):
    return {k: r[k] for k in ("id", "merchant", "expected", "balance", "due")}


def run_tool(name, filters, rows, today):
    if name not in TOOLS:
        raise ValueError("Unknown tool")
    names = {key(m): m for m in filters.merchants}
    if names:
        rows = [r for r in rows if key(r["merchant"]) in names]
    present = {key(r["merchant"]) for r in rows}
    missing = [v for k, v in names.items() if k not in present]
    if filters.last_month:
        periods = [month(today, -1)]
    else:
        periods = [month(today, i) for i in range(1 - filters.months, 1)]
    if name == "analyze_refund_trends" and not periods:
        periods = [month(today, i) for i in range(-5, 1)]

    def matches(r):
        if (
            name != "analyze_refund_trends"
            and periods
            and month(r["added"]) not in periods
        ):
            return False
        if filters.above is not None and r["expected"] <= round(filters.above * 100):
            return False
        if filters.below is not None and r["expected"] >= round(filters.below * 100):
            return False
        return bool(
            {
                "all": True,
                "open": r["balance"],
                "settled": not r["balance"],
                "partial": r["balance"] and r["received"],
                "overdue": r["late"],
            }[filters.status]
        )

    selected = [r for r in rows if matches(r)]
    scope = [", ".join(names.values()) or "All merchants"]
    if periods:
        scope.append(
            ("Activity " if name == "analyze_refund_trends" else "Added ")
            + periods[0]
            + (" to " + periods[-1] if len(periods) > 1 else "")
        )
    if filters.status != "all":
        scope.append(filters.status)
    for label, v in [("above", filters.above), ("below", filters.below)]:
        if v is not None:
            scope.append(label + " " + cash(round(v * 100)))
    lines = []
    if missing:
        lines.append("No records for " + ", ".join(missing) + ".")
    items = []
    status = "available"
    if not selected:
        status = "empty"
        lines.append("No matching refunds in this selection.")
    elif name == "get_refunds":
        stats = analyze(selected, today)
        lines.append(
            f"{cash(stats['balance'])} outstanding, including {cash(stats['overdue'])} overdue. {cash(stats['received'])} confirmed across {len(selected)} refunds."
        )
        items = selected
    elif name == "compare_merchants":
        groups = analyze(selected, today)["merchants"]
        timed = [m for m in groups if m["average"] is not None]
        if len(timed) == 2 and timed[0]["average"] != timed[1]["average"]:
            slow, fast = sorted(timed, key=lambda m: -m["average"])
            difference = slow["average"] - fast["average"]
            lines.append(
                f"{slow['merchant']} took {difference:.1f} more days on average than {fast['merchant']} among dated completions."
            )
        for m in groups[:10]:
            avg = (
                f"{m['average']} days on average"
                if m["average"] is not None
                else "no dated completions"
            )
            score = (
                f"{m['score']:g}% on time ({m['on_time']}/{m['eligible']})"
                if m["score"] is not None
                else "too few outcomes to score"
            )
            lines.append(
                f"{m['merchant']} · {m['count']} refunds · {cash(m['balance'])} open · {avg} · {score}."
            )
        if len(groups) > 10:
            lines.append("Showing the ten largest outstanding totals.")
        if len(groups) < 2:
            status = "limited"
    elif name == "analyze_refund_trends":
        net = 0
        monthly = []
        for p in periods:
            added = sum(r["expected"] for r in selected if month(r["added"]) == p)
            received = sum(
                v
                for r in selected
                for d, v in r["events"]
                if d <= today and month(d) == p
            )
            net += received
            monthly.append(received)
            lines.append(f"{p} · {cash(added)} added · {cash(received)} net received.")
        if len(monthly) > 1:
            change = monthly[-1] - monthly[-2]
            lines.append(
                f"Change from {periods[-2]} to {periods[-1]}: {cash(change)}. The current month is incomplete."
            )
        if len(periods) > 1:
            lines.append(f"Net received over this period: {cash(net)}.")
        if any(r["unknown"] for r in selected):
            lines.append("Undated confirmations excluded.")
    elif name == "predict_refund_arrival":
        ids = {r["id"] for r in selected}
        forecasts = [f for f in analyze(rows, today)["forecasts"] if f["id"] in ids]
        if not forecasts:
            lines.append("No open refunds.")
            status = "empty"
        for f in forecasts[:5]:
            estimate = "Need a start date and five dated completions."
            if f["window"]:
                a, b = f["window"]
                estimate = f"{a} to {b} from {f['n']} prior completions."
                if f["passed"]:
                    estimate += " Window passed."
                if f["risk"]:
                    estimate += " " + (
                        "Already overdue."
                        if f["risk"] == "Overdue"
                        else f"{f['risk']} delay risk."
                    )
            lines.append(f"{f['merchant']} · {cash(f['balance'])} · {estimate}")
        if forecasts and not any(f["window"] for f in forecasts):
            status = "limited"
        if len(forecasts) > 5:
            lines.append("Showing the first five by deadline.")
    else:
        late = sorted(
            [r for r in selected if r["late"]],
            key=lambda r: (r["due"], -r["balance"], r["id"]),
        )
        if late:
            first = late[0]
            days = (today - first["due"]).days
            lines.append(
                f"Start with {first['merchant']}. {cash(first['balance'])} is {days} day{'s' if days != 1 else ''} overdue. Oldest deadline first, then largest balance."
            )
            items = late
            if name == "generate_recovery_plan":
                items = late[:1]
                lines.append(
                    "Check your statement for "
                    + (
                        "the remaining credit"
                        if first["received"]
                        else "a matching credit"
                    )
                    + ". If missing, ask merchant support for a processing date and bank trace reference."
                )
                if days >= 7:
                    lines.append("Request escalation and keep the case number.")
                lines.append(
                    "Open this refund to draft a complaint and export its timeline."
                )
        else:
            lines.append("No overdue refunds in this selection.")
            status = "empty"
    return dict(
        tool=name,
        scope=" · ".join(scope),
        text="\n".join(lines),
        status=status,
        items=[summary(r) for r in items[:10]],
        truncated=len(items) > 10,
    )
