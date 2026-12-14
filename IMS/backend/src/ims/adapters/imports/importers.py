"""Manual, CSV, Excel (.xlsx) & Email Trade Import Adapters with deterministic dedup fingerprints."""

from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from openpyxl import load_workbook

from ims.domain.models.core import ExecutionEvent
from ims.domain.validation import validate_execution


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def compute_content_sha256(raw: bytes | str) -> str:
    data = raw.encode("utf-8") if isinstance(raw, str) else raw
    return hashlib.sha256(data).hexdigest()


def build_deterministic_execution_fingerprint(
    *,
    account_id: str,
    market_code: str,
    symbol: str,
    side: str,
    trade_date: str,
    price: str,
    quantity: str,
    row_seq: int = 1,
) -> str:
    """Deterministic synthetic execution ID when CSV/Excel/Email omits official execution ID."""
    canonical = f"{account_id}|{market_code}|{symbol}|{side}|{trade_date}|{price}|{quantity}|{row_seq}"
    return "FP-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]


@dataclass(frozen=True)
class ImportRowError:
    row_number: int
    messages: list[str]


@dataclass(frozen=True)
class ImportParseResult:
    source_type: str
    content_sha256: str
    events: list[ExecutionEvent] = field(default_factory=list)
    errors: list[ImportRowError] = field(default_factory=list)


def _normalize_row(
    row: dict[str, Any],
    *,
    account_id: str,
    environment: str,
    source_type: str,
    row_num: int,
    received_at_utc: str,
) -> tuple[ExecutionEvent | None, ImportRowError | None]:
    def _clean(val: Any) -> str | None:
        if val is None:
            return None
        s = str(val).strip()
        return s if s != "" else None

    market_code = _clean(row.get("market_code")) or "TWSE"
    symbol = _clean(row.get("symbol")) or ""
    side = (_clean(row.get("side")) or "").upper()
    price = _clean(row.get("price"))
    quantity = _clean(row.get("quantity"))
    fee = _clean(row.get("fee_amount"))
    tax = _clean(row.get("tax_amount"))
    currency = (_clean(row.get("currency")) or ("TWD" if market_code in {"TWSE", "TPEX"} else "USD")).upper()
    trade_date = _clean(row.get("trade_date")) or ""
    executed_at_utc = _clean(row.get("executed_at_utc")) or (f"{trade_date}T00:00:00.000000Z" if trade_date else "")
    ext_id = _clean(row.get("external_execution_id")) or build_deterministic_execution_fingerprint(
        account_id=account_id,
        market_code=market_code,
        symbol=symbol,
        side=side,
        trade_date=trade_date,
        price=price or "",
        quantity=quantity or "",
        row_seq=row_num,
    )

    payload: dict[str, Any] = {
        "environment": environment,
        "account_id": account_id,
        "market_code": market_code,
        "symbol": symbol,
        "source": source_type,
        "external_execution_id": ext_id,
        "external_order_id": _clean(row.get("external_order_id")),
        "side": side,
        "price": price,
        "quantity": quantity,
        "fee_amount": fee,
        "fee_status": _clean(row.get("fee_status")) or ("ACTUAL" if fee is not None else "UNKNOWN"),
        "tax_amount": tax,
        "tax_status": _clean(row.get("tax_status")) or ("ACTUAL" if tax is not None else "UNKNOWN"),
        "currency": currency,
        "trade_date": trade_date,
        "settlement_date": _clean(row.get("settlement_date")),
        "executed_at_utc": executed_at_utc,
        "received_at_utc": received_at_utc,
    }
    res = validate_execution(payload)
    if not res.ok or res.data is None:
        return None, ImportRowError(row_number=row_num, messages=[f"{i.field}: {i.message}" for i in res.issues])
    return res.data, None


class ManualTradeAdapter:
    source_type = "MANUAL"

    def parse(self, raw_payload: dict[str, Any], account_id: str, environment: str) -> ImportParseResult:
        now = _utc_now()
        sha = compute_content_sha256(str(sorted(raw_payload.items())))
        event, err = _normalize_row(
            raw_payload,
            account_id=account_id,
            environment=environment,
            source_type=self.source_type,
            row_num=1,
            received_at_utc=now,
        )
        return ImportParseResult(
            source_type=self.source_type,
            content_sha256=sha,
            events=[event] if event else [],
            errors=[err] if err else [],
        )


class CsvTradeAdapter:
    source_type = "CSV"

    def parse(self, raw_payload: bytes | str, account_id: str, environment: str) -> ImportParseResult:
        text = raw_payload.decode("utf-8-sig") if isinstance(raw_payload, bytes) else raw_payload
        sha = compute_content_sha256(text)
        now = _utc_now()
        reader = csv.DictReader(io.StringIO(text))
        events: list[ExecutionEvent] = []
        errors: list[ImportRowError] = []
        for idx, row in enumerate(reader, start=2):
            event, err = _normalize_row(
                row,
                account_id=account_id,
                environment=environment,
                source_type=self.source_type,
                row_num=idx,
                received_at_utc=now,
            )
            if event:
                events.append(event)
            if err:
                errors.append(err)
        return ImportParseResult(source_type=self.source_type, content_sha256=sha, events=events, errors=errors)


class ExcelTradeAdapter:
    source_type = "EXCEL"

    def parse(self, raw_payload: bytes, account_id: str, environment: str) -> ImportParseResult:
        sha = compute_content_sha256(raw_payload)
        now = _utc_now()
        wb = load_workbook(io.BytesIO(raw_payload), read_only=True, data_only=True)
        ws = wb.active
        if ws is None:
            return ImportParseResult(source_type=self.source_type, content_sha256=sha)
        rows = list(ws.iter_rows(values_only=True))
        wb.close()
        if not rows:
            return ImportParseResult(source_type=self.source_type, content_sha256=sha)
        headers = [str(h).strip() if h is not None else "" for h in rows[0]]
        events: list[ExecutionEvent] = []
        errors: list[ImportRowError] = []
        for idx, values in enumerate(rows[1:], start=2):
            if all(v is None or str(v).strip() == "" for v in values):
                continue
            row_dict = {headers[i]: values[i] for i in range(min(len(headers), len(values))) if headers[i]}
            event, err = _normalize_row(
                row_dict,
                account_id=account_id,
                environment=environment,
                source_type=self.source_type,
                row_num=idx,
                received_at_utc=now,
            )
            if event:
                events.append(event)
            if err:
                errors.append(err)
        return ImportParseResult(source_type=self.source_type, content_sha256=sha, events=events, errors=errors)


class EmailTradeAdapter:
    """Generic zh-TW trade notification email parser (actual Taishin format REQUIRES_TEST)."""

    source_type = "EMAIL"
    _LINE_RE = re.compile(
        r"(?P<date>\d{4}-\d{2}-\d{2}).*?(?P<side>買進|賣出|BUY|SELL)\s+"
        r"(?P<symbol>[A-Z0-9.]+)\s+(?P<qty>\d+(?:\.\d+)?)\s*股?\s*@\s*(?P<price>\d+(?:\.\d+)?)"
    )

    def parse(self, raw_payload: str, account_id: str, environment: str) -> ImportParseResult:
        sha = compute_content_sha256(raw_payload)
        now = _utc_now()
        events: list[ExecutionEvent] = []
        errors: list[ImportRowError] = []
        for idx, match in enumerate(self._LINE_RE.finditer(raw_payload), start=1):
            raw_side = match.group("side")
            side = "BUY" if raw_side in {"買進", "BUY"} else "SELL"
            symbol = match.group("symbol")
            market_code = "TWSE" if symbol[0].isdigit() else "NASDAQ"
            event, err = _normalize_row(
                {
                    "market_code": market_code,
                    "symbol": symbol,
                    "side": side,
                    "price": match.group("price"),
                    "quantity": match.group("qty"),
                    "trade_date": match.group("date"),
                },
                account_id=account_id,
                environment=environment,
                source_type=self.source_type,
                row_num=idx,
                received_at_utc=now,
            )
            if event:
                events.append(event)
            if err:
                errors.append(err)
        return ImportParseResult(source_type=self.source_type, content_sha256=sha, events=events, errors=errors)
