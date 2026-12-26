from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
import re
import holidays
from fastapi import HTTPException
from pydantic import Field
from app.ledger import Input, Owner, router


class Deadline(Input):
    start: date
    timeline: str = Field(max_length=80)
    state: str = Field(default="", max_length=2)
    closures: list[date] = Field(default_factory=list, max_length=30)


def calculate(spec: Deadline) -> date:
    match = re.fullmatch(
        r"(?:within\s+)?(\d{1,3})(?:\s*(?:-|–|to)\s*(\d{1,3}))?\s*(?:(working|business|calendar)\s+)?days?",
        spec.timeline,
        re.I,
    )
    if not match or not 1 <= int(match[1]) <= int(match[2] or match[1]) <= 365:
        raise ValueError("Use 1–365 days, for example 5-7 business days.")
    if not 2000 <= spec.start.year <= 2098:
        raise ValueError("Choose a start year between 2000 and 2098.")
    count = int(match[2] or match[1])
    if (match[3] or "calendar").lower() == "calendar":
        return spec.start + timedelta(days=count)
    state = spec.state.upper()
    if state and state not in holidays.IN.subdivisions:
        raise ValueError("Enter a valid Indian state code, such as MH, KA or DL.")
    closed = holidays.IN(
        subdiv=state or None,
        years=[spec.start.year, spec.start.year + 1, spec.start.year + 2],
    )
    current = spec.start
    while count:
        current += timedelta(days=1)
        if (
            current.weekday() < 5
            and current not in closed
            and current not in spec.closures
        ):
            count -= 1
    return current


@router.post("/deadline")
def deadline(spec: Deadline, owner: Owner):
    try:
        return {"due": calculate(spec)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


def estimate(start: date | None, timeline: str | None):
    if not timeline:
        return None
    try:
        return calculate(
            Deadline(
                start=start or datetime.now(ZoneInfo("Asia/Kolkata")).date(),
                timeline=timeline,
            )
        )
    except ValueError:
        return None
