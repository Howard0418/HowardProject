"""TaishinQuoteAdapter: Strictly READ-ONLY wrapper for Taishin SolPYAPI (PY_TradeD / Sol_D).

Security guarantees:
- Pure market-data subscription only (OnMatch, OnOrderBook, OnUpdateBasic, OnUpdateLastSnapshot).
- Never logs or persists plaintext credentials; all logs pass through SensitiveDataMasker.
- Resolves Configs/SYS_SOLACE.ini cleanly relative to this module.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable

from ims.infrastructure.logging import SensitiveDataMasker


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _safe_dec_str(val: Any) -> str | None:
    if val is None or val == "":
        return None
    try:
        d = Decimal(str(val).strip())
        return str(d)
    except (InvalidOperation, ValueError):
        return None


@dataclass
class TaishinQuoteEvent:
    timestamp_utc: str
    level: str
    kind: str
    message: str


class TaishinQuoteAdapter:
    """Thread-safe real-time market data adapter for Taishin PY_TradeD (Sol_D)."""

    adapter_name = "TaishinQuoteAdapter"
    source_name = "TAISHIN_QUOTE_DAPI"
    READ_ONLY_ENFORCED = True

    def __init__(
        self,
        on_quote_update: Callable[[dict[str, Any]], None] | None = None,
        sol_factory: Callable[[Any, str], Any] | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._on_quote_update = on_quote_update
        self._sol_factory = sol_factory
        self._sol: Any = None
        self._connected: bool = False
        self._is_sim: bool = True
        self._exchange: str = "TWS"
        self._verified: bool | None = None
        self._verified_message: str | None = None
        self._last_error: str | None = None
        self._subscribed: set[str] = set()
        self._quotes: dict[str, dict[str, Any]] = {}
        self._events: deque[TaishinQuoteEvent] = deque(maxlen=60)

    @staticmethod
    def is_sdk_available() -> bool:
        try:
            import PY_Trade_package.Sol_D  # noqa: F401

            return True
        except Exception:
            return False

    @staticmethod
    def solace_config_path() -> Path:
        return Path(__file__).resolve().parent / "Configs" / "SYS_SOLACE.ini"

    def _record_event(self, level: str, kind: str, message: str) -> None:
        safe_msg = SensitiveDataMasker.mask_text(str(message))
        with self._lock:
            self._events.appendleft(
                TaishinQuoteEvent(
                    timestamp_utc=_utc_now_iso(),
                    level=level,
                    kind=kind,
                    message=safe_msg,
                )
            )

    def _emit_quote(self, symbol: str, patch: dict[str, Any]) -> None:
        sym = str(symbol or "").strip().upper()
        if not sym:
            return
        with self._lock:
            existing = dict(self._quotes.get(sym, {}))
            existing.update({k: v for k, v in patch.items() if v is not None})
            existing["symbol"] = sym
            existing["market_code"] = "TWSE"
            existing["currency"] = "TWD"
            existing["source"] = self.source_name
            existing["is_stale"] = False
            existing["is_delayed"] = False
            existing["updated_at_utc"] = _utc_now_iso()
            self._quotes[sym] = existing
            snapshot = dict(existing)
        if self._on_quote_update:
            self._on_quote_update(snapshot)

    def _handle_basic(self, data: Any) -> None:
        symbol = getattr(data, "Symbol", None)
        if not symbol:
            return
        self._emit_quote(
            str(symbol),
            {
                "name": getattr(data, "ChineseName", None),
                "ref_price": _safe_dec_str(getattr(data, "TodayRefPrice", None)),
                "prev_close": _safe_dec_str(getattr(data, "PreClosePrice", None)),
                "rise_stop_price": _safe_dec_str(getattr(data, "RiseStopPrice", None)),
                "fall_stop_price": _safe_dec_str(getattr(data, "FallStopPrice", None)),
            },
        )

    def _handle_tick(self, data: Any) -> None:
        symbol = getattr(data, "Symbol", None)
        if not symbol:
            return
        match_price = _safe_dec_str(getattr(data, "MatchPrice", None))
        self._emit_quote(
            str(symbol),
            {
                "last_price": match_price,
                "match_qty": _safe_dec_str(getattr(data, "MatchQty", None)),
                "total_qty": _safe_dec_str(getattr(data, "TotalMatchQty", None)),
                "open_price": _safe_dec_str(getattr(data, "OpenPrice", None)),
                "day_high": _safe_dec_str(getattr(data, "DayHigh", None)),
                "day_low": _safe_dec_str(getattr(data, "DayLow", None)),
                "ref_price": _safe_dec_str(getattr(data, "RefPrice", None)),
                "buy_price": str(getattr(data, "BuyPrice", "")) if getattr(data, "BuyPrice", None) is not None else None,
                "sell_price": str(getattr(data, "SellPrice", "")) if getattr(data, "SellPrice", None) is not None else None,
                "match_time": str(getattr(data, "MatchTime", "") or ""),
            },
        )

    def connect(
        self,
        username: str,
        password: str,
        *,
        exchange: str = "TWS",
        is_sim: bool = True,
    ) -> dict[str, Any]:
        """Connect to Taishin Sol_D quote server."""
        with self._lock:
            if self._connected and self._sol is not None:
                self.disconnect()

            if self._sol_factory is not None:
                mdm: Any = type("_FakeMDM", (), {})()
                sol = self._sol_factory(mdm, __file__)
                rcode_ok = 0
            else:
                if not self.is_sdk_available():
                    raise RuntimeError("尚未安裝 PY_TradeD 行情套件，請先安裝 PY_TradeD wheel 套件。")
                from PY_Trade_package.MarketDataMart import MarketDataMart
                from PY_Trade_package.Sol_D import Sol_D
                from PY_Trade_package.SolPYAPI_Model import RCode

                mdm = MarketDataMart()
                sol = Sol_D(mdm, __file__)
                rcode_ok = RCode.OK

            # Bind MarketDataMart callbacks
            mdm.OnSystemEvent = lambda data: self._record_event("INFO", "SYSTEM_EVENT", f"行情系統事件：{data}")
            mdm.OnUpdateBasic = self._handle_basic
            mdm.OnMatch = self._handle_tick
            mdm.OnOrderBook = self._handle_tick
            mdm.OnUpdateLastSnapshot = lambda snap: self._handle_tick(getattr(snap, "TickData", snap))

            # Bind Sol_D verification & lifecycle callbacks
            sol.Set_OnLogEvent(lambda msg: self._record_event("INFO", "SDK_LOG", str(msg)))
            sol.Set_OnInterruptEvent(lambda info: self._record_event("WARNING", "INTERRUPT", f"連線中斷：{info}"))
            sol.Set_OnAnnouncementEvent_DAPI(lambda msg: self._record_event("INFO", "ANNOUNCEMENT", f"行情公告：{msg}"))
            sol.Set_OnSystemEvent_DAPI(
                lambda data: self._record_event("WARNING", "DAPI_SYSTEM", f"[{getattr(data, 'rcode', '')}]{getattr(data, 'msg', data)}")
            )

            def _on_login_res(is_succ: bool, msg: str) -> None:
                self._record_event("INFO" if is_succ else "ERROR", "LOGIN_RESULT", f"登入結果：成功={is_succ}，{msg}")

            def _on_verified(data: Any) -> None:
                self._verified = bool(getattr(data, "IsSucc", False))
                self._verified_message = SensitiveDataMasker.mask_text(str(getattr(data, "Msg", "")))
                self._record_event(
                    "INFO" if self._verified else "WARNING",
                    "VERIFIED",
                    f"行情驗證結果：成功={self._verified}，{self._verified_message}",
                )

            sol.Set_OnLoginResultEvent_DAPI(_on_login_res)
            sol.Set_OnVerifiedEvent_DAPI(_on_verified)
            sol.Set_OnUpdateBasic_DAPI(self._handle_basic)
            sol.Set_OnMatch_DAPI(self._handle_tick)

            self._is_sim = is_sim
            self._exchange = exchange.upper()
            mode_label = "行情驗證模式" if is_sim else "正式即時行情模式"
            self._record_event("INFO", "CONNECT", f"正在連線台新行情主機（{self._exchange} / {mode_label}）...")

            rc = sol.Login(username, password, self._exchange, is_sim)
            if rc != rcode_ok:
                self._last_error = f"台新行情主機登入失敗（代碼：{rc}），請確認帳密或是否需先完成線上驗證。"
                self._record_event("ERROR", "LOGIN_FAILED", self._last_error)
                try:
                    sol.DisConnect()
                except Exception:
                    pass
                return self.status()

            self._sol = sol
            self._connected = bool(sol.IsConnect()) if hasattr(sol, "IsConnect") else True
            self._last_error = None
            self._record_event("INFO", "CONNECTED", f"台新行情主機連線成功（{self._exchange} / {mode_label}）")
            return self.status()

    def subscribe(self, symbols: list[str]) -> dict[str, Any]:
        with self._lock:
            if not self._connected or self._sol is None:
                raise RuntimeError("尚未連線至台新行情主機，請先連線。")
            subscribed_now: list[str] = []
            failed: list[str] = []
            for raw in symbols:
                sym = str(raw or "").strip().upper()
                if not sym or len(sym) > 12:
                    continue
                rc = self._sol.Subscribe(self._exchange, sym)
                if rc == 0 or str(rc).endswith("OK"):
                    self._subscribed.add(sym)
                    subscribed_now.append(sym)
                else:
                    failed.append(f"{sym}({rc})")
            if subscribed_now:
                self._record_event("INFO", "SUBSCRIBE", f"已訂閱即時報價：{', '.join(subscribed_now)}")
            if failed:
                self._record_event("WARNING", "SUBSCRIBE_PARTIAL", f"部分標的訂閱失敗：{', '.join(failed)}")
            return {
                "subscribed": sorted(self._subscribed),
                "newly_subscribed": subscribed_now,
                "failed": failed,
            }

    def unsubscribe(self, symbols: list[str]) -> dict[str, Any]:
        with self._lock:
            if not self._connected or self._sol is None:
                self._subscribed.difference_update(s.strip().upper() for s in symbols)
                return {"subscribed": sorted(self._subscribed)}
            removed: list[str] = []
            for raw in symbols:
                sym = str(raw or "").strip().upper()
                if sym in self._subscribed:
                    try:
                        self._sol.Unsubscribe(self._exchange, sym)
                    except Exception:
                        pass
                    self._subscribed.discard(sym)
                    removed.append(sym)
            if removed:
                self._record_event("INFO", "UNSUBSCRIBE", f"已取消訂閱：{', '.join(removed)}")
            return {"subscribed": sorted(self._subscribed), "removed": removed}

    def disconnect(self) -> dict[str, Any]:
        with self._lock:
            if self._sol is not None:
                for sym in list(self._subscribed):
                    try:
                        self._sol.Unsubscribe(self._exchange, sym)
                    except Exception:
                        pass
                try:
                    self._sol.DisConnect()
                except Exception as exc:
                    self._record_event("WARNING", "DISCONNECT", f"行情斷線警告：{exc}")
            self._sol = None
            self._connected = False
            self._subscribed.clear()
            self._record_event("INFO", "DISCONNECTED", "已安全中斷台新行情主機連線")
            return self.status()

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "adapter": self.adapter_name,
                "sdk_installed": self.is_sdk_available(),
                "solace_config_exists": self.solace_config_path().is_file(),
                "read_only_enforced": self.READ_ONLY_ENFORCED,
                "connected": self._connected,
                "is_sim": self._is_sim,
                "exchange": self._exchange,
                "verified": self._verified,
                "verified_message": self._verified_message,
                "subscribed_symbols": sorted(self._subscribed),
                "live_quotes": list(self._quotes.values()),
                "last_error": self._last_error,
                "events": [
                    {
                        "timestamp_utc": e.timestamp_utc,
                        "level": e.level,
                        "kind": e.kind,
                        "message": e.message,
                    }
                    for e in list(self._events)[:25]
                ],
            }
