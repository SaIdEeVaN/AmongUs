"""Portable SQLAlchemy column types for dual SQLite WAL / PostgreSQL compatibility."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, Numeric, String
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator[datetime]):
    """Stores timezone-aware UTC datetimes and always reads back tz-aware UTC.

    SQLite strips tzinfo on read; this decorator restores UTC deterministically so
    models behave identically across SQLite and PostgreSQL.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, _dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("UTCDateTime requires a timezone-aware datetime")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, _dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class ExactDecimal(TypeDecorator[Decimal]):
    """Exact Decimal storage: native NUMERIC on PostgreSQL, canonical TEXT on SQLite.

    Avoids SQLite pysqlite floating-point Decimal conversion warnings and IEEE 754
    rounding drift while keeping native NUMERIC columns on PostgreSQL.
    """

    impl = Numeric(12, 2, asdecimal=True)
    cache_ok = True

    def __init__(self, precision: int = 12, scale: int = 2) -> None:
        super().__init__()
        self._precision = precision
        self._scale = scale
        self._quant = Decimal(10) ** (-scale)

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "sqlite":
            return dialect.type_descriptor(String(self._precision + self._scale + 4))
        return dialect.type_descriptor(Numeric(self._precision, self._scale, asdecimal=True))

    def process_bind_param(self, value: Decimal | None, dialect: Any) -> Any:
        if value is None:
            return None
        if not value.is_finite():
            raise ValueError("ExactDecimal requires a finite Decimal")
        quantized = value.quantize(self._quant)
        if dialect.name == "sqlite":
            return format(quantized, "f")
        return quantized

    def process_result_value(self, value: Any, _dialect: Any) -> Decimal | None:
        if value is None:
            return None
        if isinstance(value, Decimal):
            return value.quantize(self._quant)
        return Decimal(str(value)).quantize(self._quant)
