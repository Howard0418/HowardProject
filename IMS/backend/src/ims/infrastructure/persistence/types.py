"""ExactDecimal SQLAlchemy TypeDecorator (Canonical Decimal Text in SQLite, NUMERIC in PostgreSQL)."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import Numeric, Text
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator


def to_canonical_decimal_str(value: Decimal | str | int) -> str:
    """Convert an exact Decimal/int/str into a canonical non-scientific ASCII decimal string."""
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError("Float/bool values are prohibited for ExactDecimal; pass Decimal, int, or str.")

    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned or "," in cleaned or any(ch.isspace() for ch in cleaned):
            raise ValueError(f"Invalid decimal string format: {value!r}")
        if "e" in cleaned.lower():
            raise ValueError(f"Scientific notation is prohibited in canonical input: {value!r}")
        try:
            dec = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"Cannot parse Decimal from {value!r}") from exc
    else:
        raise TypeError(f"Unsupported type for ExactDecimal: {type(value).__name__}")

    if not dec.is_finite():
        raise ValueError(f"Non-finite Decimal (NaN/Infinity) is prohibited: {dec}")

    if dec == 0:
        return "0"

    # Format without scientific notation and trim redundant trailing zeros after decimal point.
    text = format(dec, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"", "-0"} else text


class ExactDecimal(TypeDecorator[Decimal]):
    """Stores financial numbers as Canonical Decimal Text in SQLite and NUMERIC(28, 10) in PostgreSQL."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Numeric(precision=28, scale=10))
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: Decimal | str | int | None, dialect: Dialect) -> Any:
        if value is None:
            return None
        canonical = to_canonical_decimal_str(value)
        if dialect.name == "postgresql":
            return Decimal(canonical)
        return canonical

    def process_result_value(self, value: Any, dialect: Dialect) -> Decimal | None:
        if value is None:
            return None
        if isinstance(value, Decimal):
            return value
        if isinstance(value, str):
            return Decimal(to_canonical_decimal_str(value))
        raise TypeError(f"Unexpected database return type for ExactDecimal: {type(value).__name__}")
