import math
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from .fixtures import COUNTRY_CODES, FX_CURRENCIES


@dataclass(frozen=True)
class ParsedRow:
    values: tuple[Any, ...] | None
    rejections: tuple[str, ...] = ()


def _text(row: dict[str, Any], field: str, source: Path, line: int) -> str:
    value = row.get(field)
    if not isinstance(value, str):
        raise ValueError(f"{source}:{line}: {field} must be a string")
    return value


def _timestamp(
    value: Any, field: str, source: Path, line: int, allow_number: bool = False
) -> str:
    is_text = isinstance(value, str) and bool(value.strip())
    is_number = allow_number and isinstance(value, (int, float)) and not isinstance(value, bool)
    if not (is_text or is_number):
        expected = "a timestamp string or number" if allow_number else "a timestamp string"
        raise ValueError(f"{source}:{line}: {field} must be {expected}")

    try:
        if is_number:
            seconds = float(value)
            if not math.isfinite(seconds):
                raise ValueError
            if abs(seconds) >= 100_000_000_000:
                seconds /= 1000
            parsed = datetime.fromtimestamp(seconds, tz=timezone.utc)
        else:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            parsed = parsed.replace(
                tzinfo=parsed.tzinfo or timezone.utc
            ).astimezone(timezone.utc)
    except (ValueError, OverflowError, OSError) as error:
        raise ValueError(f"{source}:{line}: {field} must be a valid timestamp") from error
    return parsed.isoformat(timespec="seconds").replace("+00:00", "Z")


def _required_date(value: str, field: str, source: Path, line: int) -> str:
    try:
        date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{source}:{line}: {field} must be an ISO date") from error
    return value


def customer(row: dict[str, Any], source: Path, line: int) -> ParsedRow:
    customer_id = _text(row, "customer_id", source, line).strip().upper()
    email = _text(row, "email", source, line).strip().lower()
    country_name = " ".join(_text(row, "country", source, line).strip().upper().split())
    updated_at = _timestamp(row.get("updated_at"), "updated_at", source, line)
    country = COUNTRY_CODES.get(country_name, country_name or "UNKNOWN")

    if not customer_id:
        return ParsedRow(None, ("Missing customer_id",))
    rejections = ("Missing country",) if country == "UNKNOWN" else ()
    return ParsedRow((customer_id, email, country, updated_at), rejections)


def order(
    row: dict[str, Any], source: Path, line: int, batch: str
) -> ParsedRow:
    order_id = _text(row, "order_id", source, line).strip().upper()
    customer_id = _text(row, "customer_id", source, line).strip().upper()
    currency = _text(row, "currency", source, line).strip().upper()
    status = _text(row, "status", source, line).strip().lower()
    created_at = _timestamp(
        row.get("created_at"), "created_at", source, line, allow_number=True
    )
    updated_at = _timestamp(
        row.get("updated_at"), "updated_at", source, line, allow_number=True
    )

    amount = row.get("amount")
    if isinstance(amount, str):
        try:
            amount = float(amount.replace(",", "").strip())
        except ValueError as error:
            raise ValueError(
                f"{source}:{line}: amount must be a number or numeric string"
            ) from error
    elif isinstance(amount, bool) or not isinstance(amount, (int, float)):
        raise ValueError(f"{source}:{line}: amount must be a number or numeric string")
    else:
        amount = float(amount)
    if not math.isfinite(amount) or amount < 0:
        raise ValueError(f"{source}:{line}: amount must be a finite non-negative number")

    if not order_id:
        return ParsedRow(None, ("Missing order_id",))
    reasons = []
    if currency not in FX_CURRENCIES | {"USD"}:
        reasons.append(f"Unsupported currency: {currency or 'blank'}")
    if not customer_id:
        reasons.append("Missing customer_id")
    return ParsedRow(
        (order_id, customer_id, round(amount, 2), currency, status,
         created_at, updated_at, batch),
        tuple(reasons),
    )


def rate(row: dict[str, Any], source: Path, line: int) -> ParsedRow:
    rate_date = _required_date(_text(row, "date", source, line), "date", source, line)
    currency = _text(row, "currency", source, line).strip().upper()
    updated_at = _timestamp(row.get("updated_at"), "updated_at", source, line)
    raw_rate = _text(row, "usd_per_unit", source, line)
    try:
        value = float(raw_rate)
    except ValueError as error:
        raise ValueError(f"{source}:{line}: usd_per_unit must be a number") from error
    if not math.isfinite(value) or value <= 0:
        raise ValueError(
            f"{source}:{line}: usd_per_unit must be a finite positive number"
        )
    if currency not in FX_CURRENCIES:
        return ParsedRow(None, ("Invalid FX rate",))
    return ParsedRow((rate_date, currency, value, updated_at))
