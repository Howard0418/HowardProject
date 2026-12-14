from decimal import Decimal

import pytest

from ims.adapters.fx import MockExchangeRateAdapter
from ims.adapters.market_data import MockMarketDataAdapter


def test_mock_market_data_quotes_history_and_transparency() -> None:
    mkt = MockMarketDataAdapter()
    mkt.seed_defaults()
    assert mkt.get_capabilities()["is_realtime"] is False

    with pytest.raises(ConnectionError):
        mkt.get_quote("TWSE", "2330")

    mkt.connect()
    q_tw = mkt.get_quote("TWSE", "2330")
    assert q_tw is not None
    assert q_tw.last_price == Decimal("1250")
    assert q_tw.freshness_status == "MOCK"

    q_delayed = mkt.get_quote("TWSE", "0050")
    assert q_delayed is not None
    assert q_delayed.freshness_status == "DELAYED"
    assert q_delayed.delay_seconds == 1200

    q_us = mkt.get_quote("NYSE", "VOO")
    assert q_us is not None
    assert q_us.exchange_scope == "PARTIAL_EXCHANGE_IEX"

    bars = mkt.get_historical_ohlcv("TWSE", "2330")
    assert len(bars) == 3
    assert bars[0].close_price == Decimal("1000")

    with pytest.raises(ValueError):
        mkt.set_quote(
            market_code="TWSE",
            symbol="2330",
            currency="TWD",
            last_price=Decimal("1255"),
            freshness_status="REALTIME",
        )


def test_mock_fx_returns_none_for_missing_pair_or_date() -> None:
    fx = MockExchangeRateAdapter()
    fx.seed_defaults()

    latest = fx.get_latest_rate("USD", "TWD")
    assert latest is not None and latest.rate == Decimal("32.0000")

    hist = fx.get_historical_rate("USD", "TWD", "2026-01-05")
    assert hist is not None and hist.rate == Decimal("31.0000")

    assert fx.get_historical_rate("USD", "TWD", "2025-01-01") is None
    assert fx.get_latest_rate("JPY", "TWD") is None
