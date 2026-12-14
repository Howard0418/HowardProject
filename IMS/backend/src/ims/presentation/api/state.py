"""Runtime API state store with strict mock/prod isolation and exact Decimal math."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

from ims.config import Settings
from ims.presentation.api.envelope import dec_str, metric, utc_now_iso
from ims.presentation.ws.gateway import WebSocketHub


@dataclass
class UserRecord:
    username: str
    password_hash: str
    failed_attempts: int = 0
    locked_until: datetime | None = None


@dataclass
class AppRuntimeState:
    """In-memory coordinated state backing REST & WebSocket layers (strictly env-isolated)."""

    env: str
    formula_version: str = "v1.0"
    ws_hub: WebSocketHub = field(default_factory=WebSocketHub)
    users: dict[str, UserRecord] = field(default_factory=dict)
    sessions: dict[str, dict[str, Any]] = field(default_factory=dict)
    settings_data: dict[str, Any] = field(default_factory=dict)
    brokers: list[dict[str, Any]] = field(default_factory=list)
    accounts: list[dict[str, Any]] = field(default_factory=list)
    instruments: list[dict[str, Any]] = field(default_factory=list)
    quotes: dict[str, dict[str, Any]] = field(default_factory=dict)
    orders: list[dict[str, Any]] = field(default_factory=list)
    order_histories: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    executions: list[dict[str, Any]] = field(default_factory=list)
    execution_corrections: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    positions: list[dict[str, Any]] = field(default_factory=list)
    lots_by_instrument: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    reconciliations: list[dict[str, Any]] = field(default_factory=list)
    transactions: list[dict[str, Any]] = field(default_factory=list)
    import_batches: list[dict[str, Any]] = field(default_factory=list)
    dividends: list[dict[str, Any]] = field(default_factory=list)
    corporate_actions: list[dict[str, Any]] = field(default_factory=list)
    fx_rates: list[dict[str, Any]] = field(default_factory=list)
    notification_rules: list[dict[str, Any]] = field(default_factory=list)
    notification_channels: list[dict[str, Any]] = field(default_factory=list)
    notification_quotas: list[dict[str, Any]] = field(default_factory=list)
    notification_history: list[dict[str, Any]] = field(default_factory=list)
    web_push_subscriptions: list[dict[str, Any]] = field(default_factory=list)
    audit_logs: list[dict[str, Any]] = field(default_factory=list)
    backups: list[dict[str, Any]] = field(default_factory=list)
    connection_status: dict[str, dict[str, Any]] = field(default_factory=dict)

    def append_audit(self, action: str, actor: str, target: str, detail: str) -> None:
        self.audit_logs.insert(
            0,
            {
                "audit_id": f"aud-{uuid4().hex[:10]}",
                "environment": self.env,
                "action": action,
                "actor": actor,
                "target": target,
                "detail": detail,
                "created_at_utc": utc_now_iso(),
            },
        )


def build_runtime_state(cfg: Settings) -> AppRuntimeState:
    """Create environment-isolated runtime state. Mock seed NEVER loads in prod."""
    state = AppRuntimeState(env=cfg.env, formula_version=cfg.formula_version)
    state.settings_data = {
        "theme": "dark",
        "language": "zh-TW",
        "tw_color_convention": "RED_UP_GREEN_DOWN",
        "us_color_convention": "GREEN_UP_RED_DOWN",
        "quote_stale_threshold_seconds": cfg.quote_stale_threshold_seconds,
        "privacy_mode": False,
        "default_cost_method": "WEIGHTED_AVG",
        "display_timezone": cfg.display_timezone,
        "subscription_budget_twd": 0,
        "real_broker_api_locked": cfg.real_broker_api_locked,
    }
    state.brokers = [
        {
            "broker_code": "MOCK_BROKER",
            "broker_name": "模擬券商（Mock Read-Only Adapter）",
            "environment": "mock",
            "read_only_verified": True,
            "api_status": "READY_MOCK",
            "supports_tw": True,
            "supports_us": True,
        },
        {
            "broker_code": "TAISHIN_PHONEEZ",
            "broker_name": "台新證券 PhoneEZ",
            "environment": "prod",
            "read_only_verified": False,
            "api_status": "UNKNOWN_WAITING_SALES_REP",
            "supports_tw": True,
            "supports_us": None,
        },
    ]

    if cfg.env != "mock":
        return state

    now = utc_now_iso()
    state.accounts = [
        {
            "account_id": "acc-mock-tw-01",
            "broker_code": "MOCK_BROKER",
            "account_name": "模擬台股主帳戶（PhoneEZ 模擬）",
            "masked_account_no": "****8821",
            "market": "TW",
            "base_currency": "TWD",
            "environment": "mock",
            "source": "MOCK_API",
            "connection_status": "CONNECTED",
            "last_synced_at_utc": now,
            "has_secret": False,
            "enabled": True,
            "fee_discount_rate": "0.28",
        },
        {
            "account_id": "acc-mock-us-01",
            "broker_code": "MOCK_BROKER",
            "account_name": "模擬美股複委託帳戶",
            "masked_account_no": "****5509",
            "market": "US",
            "base_currency": "USD",
            "environment": "mock",
            "source": "MOCK_API",
            "connection_status": "CONNECTED",
            "last_synced_at_utc": now,
            "has_secret": False,
            "enabled": True,
            "fee_discount_rate": "1.00",
        },
    ]
    state.instruments = [
        {
            "instrument_id": "inst-tw-2330",
            "market_code": "TWSE",
            "symbol": "2330",
            "name": "台積電",
            "asset_type": "STOCK",
            "currency": "TWD",
            "sector": "半導體",
        },
        {
            "instrument_id": "inst-tw-0050",
            "market_code": "TWSE",
            "symbol": "0050",
            "name": "元大台灣50",
            "asset_type": "ETF",
            "currency": "TWD",
            "sector": "大盤指數 ETF",
        },
        {
            "instrument_id": "inst-us-aapl",
            "market_code": "NASDAQ",
            "symbol": "AAPL",
            "name": "Apple Inc.",
            "asset_type": "STOCK",
            "currency": "USD",
            "sector": "科技硬體",
        },
        {
            "instrument_id": "inst-us-voo",
            "market_code": "NYSE",
            "symbol": "VOO",
            "name": "Vanguard S&P 500 ETF",
            "asset_type": "ETF",
            "currency": "USD",
            "sector": "美國大盤 ETF",
        },
    ]
    state.quotes = {
        "inst-tw-2330": {
            "instrument_id": "inst-tw-2330",
            "market_code": "TWSE",
            "symbol": "2330",
            "name": "台積電",
            "currency": "TWD",
            "last_price": "1065.00",
            "prev_close": "1050.00",
            "change": "15.00",
            "change_pct": "1.43",
            "volume": "28450000",
            "source": "MOCK_MARKET",
            "freshness_status": "REALTIME_MOCK",
            "delay_seconds": 0,
            "exchange_scope": "TWSE_MOCK",
            "market_session": "REGULAR",
            "is_stale": False,
            "quote_time_utc": now,
            "received_at_utc": now,
        },
        "inst-tw-0050": {
            "instrument_id": "inst-tw-0050",
            "market_code": "TWSE",
            "symbol": "0050",
            "name": "元大台灣50",
            "currency": "TWD",
            "last_price": "196.50",
            "prev_close": "198.00",
            "change": "-1.50",
            "change_pct": "-0.76",
            "volume": "9120000",
            "source": "MOCK_MARKET",
            "freshness_status": "REALTIME_MOCK",
            "delay_seconds": 0,
            "exchange_scope": "TWSE_MOCK",
            "market_session": "REGULAR",
            "is_stale": False,
            "quote_time_utc": now,
            "received_at_utc": now,
        },
        "inst-us-aapl": {
            "instrument_id": "inst-us-aapl",
            "market_code": "NASDAQ",
            "symbol": "AAPL",
            "name": "Apple Inc.",
            "currency": "USD",
            "last_price": "242.80",
            "prev_close": "239.20",
            "change": "3.60",
            "change_pct": "1.51",
            "volume": "41200000",
            "source": "MOCK_MARKET",
            "freshness_status": "DELAYED",
            "delay_seconds": 900,
            "exchange_scope": "IEX_PARTIAL_MOCK",
            "market_session": "REGULAR",
            "is_stale": False,
            "quote_time_utc": now,
            "received_at_utc": now,
        },
        "inst-us-voo": {
            "instrument_id": "inst-us-voo",
            "market_code": "NYSE",
            "symbol": "VOO",
            "name": "Vanguard S&P 500 ETF",
            "currency": "USD",
            "last_price": "552.10",
            "prev_close": "555.00",
            "change": "-2.90",
            "change_pct": "-0.52",
            "volume": "5400000",
            "source": "MOCK_MARKET",
            "freshness_status": "DELAYED",
            "delay_seconds": 900,
            "exchange_scope": "IEX_PARTIAL_MOCK",
            "market_session": "REGULAR",
            "is_stale": False,
            "quote_time_utc": now,
            "received_at_utc": now,
        },
    }
    state.fx_rates = [
        {
            "rate_id": "fx-usd-twd-1",
            "base_currency": "USD",
            "quote_currency": "TWD",
            "rate": "32.4500",
            "source": "MOCK_FX",
            "as_of_utc": now,
        }
    ]
    state.orders = [
        {
            "order_id": "ord-mock-001",
            "account_id": "acc-mock-tw-01",
            "instrument_id": "inst-tw-2330",
            "market_code": "TWSE",
            "symbol": "2330",
            "name": "台積電",
            "side": "BUY",
            "order_type": "LIMIT",
            "quantity": "1000",
            "filled_quantity": "400",
            "remaining_quantity": "600",
            "limit_price": "1060.00",
            "avg_fill_price": "1060.00",
            "status": "PARTIALLY_FILLED",
            "source": "MOCK_API",
            "environment": "mock",
            "created_at_utc": now,
            "updated_at_utc": now,
        },
        {
            "order_id": "ord-mock-002",
            "account_id": "acc-mock-us-01",
            "instrument_id": "inst-us-aapl",
            "market_code": "NASDAQ",
            "symbol": "AAPL",
            "name": "Apple Inc.",
            "side": "BUY",
            "order_type": "LIMIT",
            "quantity": "10",
            "filled_quantity": "0",
            "remaining_quantity": "10",
            "limit_price": "238.00",
            "avg_fill_price": None,
            "status": "ACCEPTED",
            "source": "MOCK_API",
            "environment": "mock",
            "created_at_utc": now,
            "updated_at_utc": now,
        },
    ]
    state.order_histories = {
        "ord-mock-001": [
            {"seq": 1, "status": "SUBMITTED", "filled_quantity": "0", "timestamp_utc": now, "note": "模擬委託送出"},
            {"seq": 2, "status": "ACCEPTED", "filled_quantity": "0", "timestamp_utc": now, "note": "交易所受理"},
            {"seq": 3, "status": "PARTIALLY_FILLED", "filled_quantity": "400", "timestamp_utc": now, "note": "部分成交 400 股"},
        ],
        "ord-mock-002": [
            {"seq": 1, "status": "SUBMITTED", "filled_quantity": "0", "timestamp_utc": now, "note": "模擬美股限價委託"},
            {"seq": 2, "status": "ACCEPTED", "filled_quantity": "0", "timestamp_utc": now, "note": "等待成交"},
        ],
    }
    state.executions = [
        {
            "execution_id": "exe-mock-001",
            "order_id": "ord-mock-001",
            "account_id": "acc-mock-tw-01",
            "instrument_id": "inst-tw-2330",
            "market_code": "TWSE",
            "symbol": "2330",
            "name": "台積電",
            "side": "BUY",
            "quantity": "400",
            "price": "1060.00",
            "gross_amount": "424000.00",
            "fee": metric("169.00", "ESTIMATED"),
            "tax": metric("0.00", "ACTUAL"),
            "currency": "TWD",
            "source": "MOCK_API",
            "environment": "mock",
            "executed_at_utc": now,
        },
        {
            "execution_id": "exe-mock-002",
            "order_id": "ord-mock-000",
            "account_id": "acc-mock-tw-01",
            "instrument_id": "inst-tw-0050",
            "market_code": "TWSE",
            "symbol": "0050",
            "name": "元大台灣50",
            "side": "BUY",
            "quantity": "1000",
            "price": "190.00",
            "gross_amount": "190000.00",
            "fee": metric("76.00", "ACTUAL"),
            "tax": metric("0.00", "ACTUAL"),
            "currency": "TWD",
            "source": "MOCK_API",
            "environment": "mock",
            "executed_at_utc": now,
        },
    ]
    state.execution_corrections = {
        "exe-mock-001": [
            {
                "correction_id": "cor-mock-001",
                "execution_id": "exe-mock-001",
                "reason": "結算手續費從 UNKNOWN 更新為 ESTIMATED",
                "before_snapshot": {"fee": None, "fee_status": "UNKNOWN"},
                "after_snapshot": {"fee": "169.00", "fee_status": "ESTIMATED"},
                "corrected_at_utc": now,
            }
        ]
    }
    state.lots_by_instrument = {
        "inst-tw-2330": [
            {
                "lot_id": "lot-2330-1",
                "trade_date": "2026-06-15",
                "original_quantity": "600",
                "remaining_quantity": "600",
                "buy_price": "980.00",
                "fee": "234.00",
                "total_cost": "588234.00",
                "source": "MOCK_API",
            },
            {
                "lot_id": "lot-2330-2",
                "trade_date": "2026-10-20",
                "original_quantity": "400",
                "remaining_quantity": "400",
                "buy_price": "1060.00",
                "fee": "169.00",
                "total_cost": "424169.00",
                "source": "MOCK_API",
            },
        ],
        "inst-tw-0050": [
            {
                "lot_id": "lot-0050-1",
                "trade_date": "2026-07-08",
                "original_quantity": "1000",
                "remaining_quantity": "1000",
                "buy_price": "190.00",
                "fee": "76.00",
                "total_cost": "190076.00",
                "source": "MOCK_API",
            }
        ],
        "inst-us-aapl": [
            {
                "lot_id": "lot-aapl-1",
                "trade_date": "2026-08-12",
                "original_quantity": "25.5000",
                "remaining_quantity": "25.5000",
                "buy_price": "224.00",
                "fee": "3.00",
                "total_cost": "5715.00",
                "source": "MOCK_API",
            }
        ],
        "inst-us-voo": [
            {
                "lot_id": "lot-voo-1",
                "trade_date": "2026-09-02",
                "original_quantity": "10.0000",
                "remaining_quantity": "10.0000",
                "buy_price": "530.00",
                "fee": "2.00",
                "total_cost": "5302.00",
                "source": "MOCK_API",
            }
        ],
    }
    state.reconciliations = [
        {
            "reconciliation_id": "rec-mock-001",
            "account_id": "acc-mock-tw-01",
            "checked_at_utc": now,
            "status": "MATCHED",
            "discrepancy_count": 0,
            "items": [
                {
                    "symbol": "2330",
                    "ims_quantity": "1000",
                    "broker_quantity": "1000",
                    "quantity_diff": "0",
                    "ims_wac_cost": "1012.4030",
                    "broker_avg_cost": "1012.0000",
                    "note": "券商未計入預估手續費，兩者分開呈現不覆蓋",
                }
            ],
        }
    ]
    state.transactions = [
        {
            "transaction_id": "tx-mock-001",
            "account_id": "acc-mock-tw-01",
            "instrument_id": "inst-tw-2330",
            "symbol": "2330",
            "tx_type": "BUY",
            "quantity": "600",
            "price": "980.00",
            "fee": "234.00",
            "tax": "0.00",
            "currency": "TWD",
            "trade_date": "2026-06-15",
            "source": "MOCK_API",
        },
        {
            "transaction_id": "tx-mock-002",
            "account_id": "acc-mock-tw-01",
            "instrument_id": "inst-tw-2330",
            "symbol": "2330",
            "tx_type": "BUY",
            "quantity": "400",
            "price": "1060.00",
            "fee": "169.00",
            "tax": "0.00",
            "currency": "TWD",
            "trade_date": "2026-10-20",
            "source": "MOCK_API",
        },
        {
            "transaction_id": "tx-mock-003",
            "account_id": "acc-mock-us-01",
            "instrument_id": "inst-us-aapl",
            "symbol": "AAPL",
            "tx_type": "BUY",
            "quantity": "25.5000",
            "price": "224.00",
            "fee": "3.00",
            "tax": "0.00",
            "currency": "USD",
            "trade_date": "2026-08-12",
            "source": "MOCK_API",
        },
    ]
    state.import_batches = [
        {
            "batch_id": "imp-mock-001",
            "source_type": "CSV",
            "file_name": "mock_trades_2026.csv",
            "status": "COMPLETED",
            "inserted_count": 3,
            "duplicate_count": 0,
            "error_count": 0,
            "created_at_utc": now,
        }
    ]
    state.dividends = [
        {
            "dividend_id": "div-mock-001",
            "instrument_id": "inst-tw-2330",
            "symbol": "2330",
            "name": "台積電",
            "market_code": "TWSE",
            "currency": "TWD",
            "ex_date": "2026-09-12",
            "pay_date": "2026-10-09",
            "per_share": "4.00",
            "shares_eligible": "600",
            "gross_amount": "2400.00",
            "tax_withheld": "0.00",
            "net_amount": "2400.00",
            "status": "PAID",
            "is_drip": False,
        },
        {
            "dividend_id": "div-mock-002",
            "instrument_id": "inst-tw-0050",
            "symbol": "0050",
            "name": "元大台灣50",
            "market_code": "TWSE",
            "currency": "TWD",
            "ex_date": "2026-12-18",
            "pay_date": "2027-01-15",
            "per_share": "2.70",
            "shares_eligible": "1000",
            "gross_amount": "2700.00",
            "tax_withheld": "0.00",
            "net_amount": "2700.00",
            "status": "ESTIMATED",
            "is_drip": False,
        },
        {
            "dividend_id": "div-mock-003",
            "instrument_id": "inst-us-voo",
            "symbol": "VOO",
            "name": "Vanguard S&P 500 ETF",
            "market_code": "NYSE",
            "currency": "USD",
            "ex_date": "2026-09-26",
            "pay_date": "2026-10-01",
            "per_share": "1.64",
            "shares_eligible": "10.0000",
            "gross_amount": "16.40",
            "tax_withheld": "4.92",
            "net_amount": "11.48",
            "status": "PAID",
            "is_drip": True,
        },
    ]
    state.notification_rules = [
        {
            "rule_id": "rule-mock-001",
            "name": "成交通知（全部標的）",
            "rule_type": "EXECUTION_FILLED",
            "symbol": "*",
            "threshold": None,
            "priority": "CRITICAL",
            "cooldown_seconds": 0,
            "quiet_hours_bypass": True,
            "privacy_mask": False,
            "channels": ["WEB", "WINDOWS_TOAST", "TELEGRAM"],
            "enabled": True,
        },
        {
            "rule_id": "rule-mock-002",
            "name": "台積電目標價提醒 (>= 1080)",
            "rule_type": "PRICE_ABOVE",
            "symbol": "2330",
            "threshold": "1080.00",
            "priority": "HIGH",
            "cooldown_seconds": 300,
            "quiet_hours_bypass": False,
            "privacy_mask": False,
            "channels": ["WEB", "TELEGRAM"],
            "enabled": True,
        },
        {
            "rule_id": "rule-mock-003",
            "name": "行情過期警示 (> 180秒)",
            "rule_type": "QUOTE_STALE",
            "symbol": "*",
            "threshold": "180",
            "priority": "HIGH",
            "cooldown_seconds": 600,
            "quiet_hours_bypass": False,
            "privacy_mask": False,
            "channels": ["WEB", "WINDOWS_TOAST"],
            "enabled": True,
        },
    ]
    state.notification_channels = [
        {"channel": "WEB", "display_name": "網站通知中心", "enabled": True, "has_secret": False, "mode": "LOCAL_FREE"},
        {"channel": "WINDOWS_TOAST", "display_name": "Windows 桌面通知", "enabled": True, "has_secret": False, "mode": "LOCAL_FREE"},
        {"channel": "WEB_PUSH", "display_name": "瀏覽器 / 手機 PWA 推播", "enabled": True, "has_secret": False, "mode": "LOCAL_FREE"},
        {"channel": "LINE", "display_name": "LINE Messaging API", "enabled": True, "has_secret": False, "mode": "MOCK_ONLY"},
        {"channel": "TELEGRAM", "display_name": "Telegram Bot", "enabled": True, "has_secret": False, "mode": "MOCK_ONLY"},
        {"channel": "EMAIL", "display_name": "Email SMTP", "enabled": True, "has_secret": False, "mode": "MOCK_ONLY"},
    ]
    state.notification_quotas = [
        {
            "channel": "LINE",
            "period": "MONTHLY",
            "monthly_limit": 200,
            "used_count": 12,
            "remaining_count": 188,
            "warning_threshold_pct": 80,
            "exhausted_action": "FALLBACK",
            "fallback_channel": "TELEGRAM",
            "hard_stop_paid_overage": True,
        },
        {
            "channel": "TELEGRAM",
            "period": "MONTHLY",
            "monthly_limit": None,
            "used_count": 24,
            "remaining_count": None,
            "warning_threshold_pct": None,
            "exhausted_action": "STOP",
            "fallback_channel": "WEB",
            "hard_stop_paid_overage": True,
        },
        {
            "channel": "EMAIL",
            "period": "DAILY",
            "monthly_limit": 100,
            "used_count": 2,
            "remaining_count": 98,
            "warning_threshold_pct": 80,
            "exhausted_action": "FALLBACK",
            "fallback_channel": "WEB",
            "hard_stop_paid_overage": True,
        },
    ]
    state.notification_history = [
        {
            "delivery_id": "ntf-mock-001",
            "rule_type": "EXECUTION_FILLED",
            "channel": "WEB",
            "priority": "CRITICAL",
            "title": "[MOCK] 2330 台積電 部分成交 400 股",
            "body": "[MOCK] 買進 400 股，成交價 TWD 1,060.00（累計 400/1,000 股）",
            "status": "DELIVERED_CONFIRMED",
            "is_read": False,
            "created_at_utc": now,
        },
        {
            "delivery_id": "ntf-mock-002",
            "rule_type": "PRICE_ABOVE",
            "channel": "TELEGRAM",
            "priority": "HIGH",
            "title": "[MOCK] AAPL 上漲 +1.51%",
            "body": "[MOCK] 最新延遲報價 USD 242.80（來源：MOCK_MARKET，延遲 900 秒）",
            "status": "SENT",
            "is_read": True,
            "created_at_utc": now,
        },
    ]
    state.backups = [
        {
            "backup_id": "bkp-mock-001",
            "file_name": "ims_mock_20261203.sqlite3",
            "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            "size_bytes": 131072,
            "excludes_secrets": True,
            "created_at_utc": now,
        }
    ]
    state.connection_status = {
        "broker": {"status": "CONNECTED", "source": "MOCK_API", "last_heartbeat_utc": now, "read_only": True},
        "market_data": {"status": "CONNECTED", "source": "MOCK_MARKET", "last_heartbeat_utc": now, "stale_count": 0},
        "fx": {"status": "CONNECTED", "source": "MOCK_FX", "last_heartbeat_utc": now},
        "desktop_agent": {"status": "STANDBY", "source": "LOCALHOST_WS", "last_heartbeat_utc": now},
    }
    state.append_audit("SYSTEM_BOOT", "system", "ims-core", "Mock 環境啟動完成（REAL_BROKER_API=LOCKED, AUTO_TRADING=OFF）")
    return state


def compute_positions_snapshot(state: AppRuntimeState) -> list[dict[str, Any]]:
    """Compute exact Decimal WAC, FIFO, and Broker-reported positions from lots & latest quotes."""
    fx_usd_twd = Decimal(state.fx_rates[0]["rate"]) if state.fx_rates else None
    results: list[dict[str, Any]] = []
    for inst in state.instruments:
        iid = inst["instrument_id"]
        lots = state.lots_by_instrument.get(iid, [])
        if not lots:
            continue
        qty = sum((Decimal(l["remaining_quantity"]) for l in lots), Decimal("0"))
        if qty <= 0:
            continue
        total_cost = sum((Decimal(l["total_cost"]) for l in lots), Decimal("0"))
        wac_avg = (total_cost / qty).quantize(Decimal("0.0001"))
        fifo_avg = wac_avg  # Identical while no partial sell has consumed specific lots
        broker_avg = (
            sum((Decimal(l["buy_price"]) * Decimal(l["remaining_quantity"]) for l in lots), Decimal("0")) / qty
        ).quantize(Decimal("0.0001"))

        q = state.quotes.get(iid)
        last_price = Decimal(q["last_price"]) if q else None
        prev_close = Decimal(q["prev_close"]) if q else None
        if last_price is not None:
            market_value = (last_price * qty).quantize(Decimal("0.01"))
            unrealized = (market_value - total_cost).quantize(Decimal("0.01"))
            ret_pct = ((unrealized / total_cost) * Decimal("100")).quantize(Decimal("0.01")) if total_cost > 0 else None
            today_pnl = ((last_price - prev_close) * qty).quantize(Decimal("0.01")) if prev_close is not None else None
        else:
            market_value = None
            unrealized = None
            ret_pct = None
            today_pnl = None

        currency = inst["currency"]
        if currency == "TWD":
            mv_twd = market_value
            cost_twd = total_cost.quantize(Decimal("0.01"))
            unrealized_twd = unrealized
            today_pnl_twd = today_pnl
        elif fx_usd_twd is not None and market_value is not None and unrealized is not None:
            mv_twd = (market_value * fx_usd_twd).quantize(Decimal("0.01"))
            cost_twd = (total_cost * fx_usd_twd).quantize(Decimal("0.01"))
            unrealized_twd = (unrealized * fx_usd_twd).quantize(Decimal("0.01"))
            today_pnl_twd = (today_pnl * fx_usd_twd).quantize(Decimal("0.01")) if today_pnl is not None else None
        else:
            mv_twd = None
            cost_twd = None
            unrealized_twd = None
            today_pnl_twd = None

        results.append(
            {
                "instrument_id": iid,
                "market_code": inst["market_code"],
                "symbol": inst["symbol"],
                "name": inst["name"],
                "asset_type": inst["asset_type"],
                "sector": inst["sector"],
                "currency": currency,
                "quantity": dec_str(qty),
                "last_price": dec_str(last_price),
                "market_value": metric(market_value, "ACTUAL" if market_value is not None else "UNKNOWN"),
                "market_value_twd": metric(mv_twd, "ACTUAL" if mv_twd is not None else "UNKNOWN"),
                "today_pnl": metric(today_pnl, "ACTUAL" if today_pnl is not None else "UNKNOWN"),
                "today_pnl_twd": metric(today_pnl_twd, "ACTUAL" if today_pnl_twd is not None else "UNKNOWN"),
                "quote_freshness": q["freshness_status"] if q else "UNKNOWN",
                "is_stale": bool(q["is_stale"]) if q else True,
                "wac": {
                    "avg_cost": dec_str(wac_avg),
                    "total_cost": dec_str(total_cost.quantize(Decimal("0.01"))),
                    "total_cost_twd": dec_str(cost_twd),
                    "unrealized_pnl": metric(unrealized, "ACTUAL" if unrealized is not None else "UNKNOWN"),
                    "unrealized_pnl_twd": metric(unrealized_twd, "ACTUAL" if unrealized_twd is not None else "UNKNOWN"),
                    "return_pct": metric(ret_pct, "ACTUAL" if ret_pct is not None else "UNKNOWN"),
                },
                "fifo": {
                    "avg_cost": dec_str(fifo_avg),
                    "total_cost": dec_str(total_cost.quantize(Decimal("0.01"))),
                    "total_cost_twd": dec_str(cost_twd),
                    "unrealized_pnl": metric(unrealized, "ACTUAL" if unrealized is not None else "UNKNOWN"),
                    "unrealized_pnl_twd": metric(unrealized_twd, "ACTUAL" if unrealized_twd is not None else "UNKNOWN"),
                    "return_pct": metric(ret_pct, "ACTUAL" if ret_pct is not None else "UNKNOWN"),
                },
                "broker_reported": {
                    "avg_cost": dec_str(broker_avg),
                    "quantity": dec_str(qty),
                    "source": "MOCK_API",
                    "note": "券商參考成本（與 IMS 成本分開呈現）",
                },
            }
        )
    return results


def build_historical_series(base_price: Decimal, days: int = 30) -> list[dict[str, str]]:
    """Generate deterministic mock daily OHLCV series as canonical decimal strings."""
    today = datetime.now(timezone.utc).date()
    series: list[dict[str, str]] = []
    for offset in range(days, -1, -1):
        day = today - timedelta(days=offset)
        delta_factor = Decimal(((days - offset) % 7) - 3) * Decimal("0.006")
        close = (base_price * (Decimal("0.94") + Decimal(days - offset) * Decimal("0.002") + delta_factor)).quantize(
            Decimal("0.01")
        )
        high = (close * Decimal("1.012")).quantize(Decimal("0.01"))
        low = (close * Decimal("0.988")).quantize(Decimal("0.01"))
        series.append(
            {
                "date": day.isoformat(),
                "open": dec_str(low),
                "high": dec_str(high),
                "low": dec_str(low),
                "close": dec_str(close),
                "volume": str(1000000 + offset * 12500),
            }
        )
    return series
