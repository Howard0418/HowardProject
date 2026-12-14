from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import ForeignKey, Integer, String, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from ims.infrastructure.persistence.database import build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.types import ExactDecimal, to_canonical_decimal_str


class _TestBase(DeclarativeBase):
    pass


class _ParentRow(_TestBase):
    __tablename__ = "_test_parent_wal"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(32), nullable=False)


class _DecimalRow(_TestBase):
    __tablename__ = "_test_decimal_wal"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("_test_parent_wal.id"), nullable=False)
    qty: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    fee: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (Decimal("0.00000001"), "0.00000001"),
        (Decimal("1E-8"), "0.00000001"),
        (Decimal("-0.000"), "0"),
        (Decimal("1050.89750000"), "1050.8975"),
        (Decimal("999999999999999999.12345678"), "999999999999999999.12345678"),
        ("123.4500", "123.45"),
        (1000, "1000"),
    ],
)
def test_canonical_decimal_formatting(raw: Decimal | str | int, expected: str) -> None:
    assert to_canonical_decimal_str(raw) == expected


@pytest.mark.parametrize("bad", [0.1, True, Decimal("NaN"), Decimal("Infinity"), "1E-8", "1,000", " 12 3 "])
def test_canonical_decimal_rejects_unsafe_values(bad: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        to_canonical_decimal_str(bad)  # type: ignore[arg-type]


def test_sqlite_wal_pragmas_foreign_keys_and_decimal_roundtrip(tmp_path: Path) -> None:
    db_file = tmp_path / "ims_mock.db"
    engine = build_sqlite_engine(db_file, busy_timeout_ms=5000)
    try:
        _TestBase.metadata.create_all(engine)
        with engine.connect() as conn:
            assert conn.execute(text("PRAGMA journal_mode;")).scalar() == "wal"
            assert conn.execute(text("PRAGMA foreign_keys;")).scalar() == 1
            assert conn.execute(text("PRAGMA busy_timeout;")).scalar() == 5000

        session_factory = create_session_factory(engine)
        with session_factory() as session:
            parent = _ParentRow(id=1, name="p1")
            session.add(parent)
            session.flush()
            row = _DecimalRow(id=1, parent_id=1, qty=Decimal("0.00000001"), fee=None)
            session.add(row)
            session.commit()

        with session_factory() as session:
            loaded = session.get(_DecimalRow, 1)
            assert loaded is not None
            assert loaded.qty == Decimal("0.00000001")
            assert loaded.fee is None

        with session_factory() as session:
            session.add(_DecimalRow(id=2, parent_id=999, qty=Decimal("1"), fee=None))
            with pytest.raises(IntegrityError):
                session.commit()
    finally:
        engine.dispose()
