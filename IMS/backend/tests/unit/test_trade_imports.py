import io
from decimal import Decimal

from openpyxl import Workbook

from ims.adapters.imports import (
    CsvTradeAdapter,
    EmailTradeAdapter,
    ExcelTradeAdapter,
    ManualTradeAdapter,
)


def test_manual_trade_adapter_preserves_unknown_fee() -> None:
    res = ManualTradeAdapter().parse(
        {
            "market_code": "TWSE",
            "symbol": "2330",
            "side": "BUY",
            "price": "1000",
            "quantity": "100",
            "trade_date": "2026-12-03",
        },
        account_id="acct-mock",
        environment="mock",
    )
    assert len(res.events) == 1
    assert res.errors == []
    assert res.events[0].fee_amount is None
    assert res.events[0].fee_status == "UNKNOWN"


def test_csv_trade_adapter_parses_valid_and_reports_invalid_rows() -> None:
    csv_text = (
        "market_code,symbol,side,price,quantity,fee_amount,tax_amount,currency,trade_date\n"
        "TWSE,2330,BUY,1000,1000,855,0,TWD,2026-01-05\n"
        "TWSE,2330,BUY,-50,100,,,TWD,2026-01-06\n"
    )
    adapter = CsvTradeAdapter()
    res1 = adapter.parse(csv_text, account_id="acct-mock", environment="mock")
    res2 = adapter.parse(csv_text, account_id="acct-mock", environment="mock")
    assert len(res1.events) == 1
    assert len(res1.errors) == 1
    assert res1.events[0].gross_amount == Decimal("1000000")
    assert res1.events[0].external_execution_id == res2.events[0].external_execution_id
    assert res1.content_sha256 == res2.content_sha256


def test_excel_trade_adapter_parses_xlsx_bytes() -> None:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["market_code", "symbol", "side", "price", "quantity", "currency", "trade_date"])
    ws.append(["NYSE", "VOO", "BUY", "500.00", "0.50000000", "USD", "2026-01-05"])
    buf = io.BytesIO()
    wb.save(buf)

    res = ExcelTradeAdapter().parse(buf.getvalue(), account_id="acct-mock", environment="mock")
    assert len(res.events) == 1
    assert res.errors == []
    assert res.events[0].quantity == Decimal("0.50000000")
    assert res.events[0].gross_amount == Decimal("250.00")


def test_email_trade_adapter_parses_synthetic_zh_tw_notice() -> None:
    email_body = "【模擬成交通知】2026-12-03 買進 2330 100股 @ 1020.5\n2026-12-03 賣出 AAPL 1.25股 @ 230.00"
    res = EmailTradeAdapter().parse(email_body, account_id="acct-mock", environment="mock")
    assert len(res.events) == 2
    assert res.events[0].symbol == "2330" and res.events[0].side == "BUY"
    assert res.events[1].symbol == "AAPL" and res.events[1].side == "SELL"
    assert res.events[1].quantity == Decimal("1.25")
