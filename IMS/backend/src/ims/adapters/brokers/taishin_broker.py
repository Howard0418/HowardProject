"""TaishinMasterTradeAdapter: Strictly READ-ONLY wrapper for Taishin / MasterLink MasterTradePy SDK.

Security guarantees:
- NEVER wraps, imports, or invokes NewOrder, ChangeOrderQty, ChangeOrderPrice, or CancelOrder.
- NEVER logs or persists plaintext username/password; all event messages pass through SensitiveDataMasker.
- Account numbers returned to UI are masked (e.g. ****1234).
- Supports verification/simulation mode (is_sim=True) before formal production mode (is_sim=False).
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

from ims.infrastructure.logging import SensitiveDataMasker


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def mask_account_no(raw: str) -> str:
    text = str(raw or "").strip()
    if len(text) <= 4:
        return "****"
    return f"{'*' * max(4, len(text) - 4)}{text[-4:]}"


def _safe_dec_str(val: Any, default: str | None = None) -> str | None:
    if val is None or val == "":
        return default
    try:
        return str(Decimal(str(val).strip()))
    except (InvalidOperation, ValueError):
        return default


def _map_order_status(status_code: str) -> str:
    code = str(status_code or "").strip()
    mapping = {
        "0": "PENDING",
        "3": "PENDING",
        "5": "PENDING",
        "6": "PENDING",
        "7": "SUBMITTED",
        "81": "CANCELLED",
        "90": "FILLED",
        "91": "CANCELLED",
        "95": "UNKNOWN",
        "99": "REJECTED",
        "101": "OPEN",
        "110": "PARTIALLY_FILLED",
        "111": "FILLED",
        "120": "CANCELLED",
    }
    return mapping.get(code, f"STATUS_{code}" if code else "UNKNOWN")


@dataclass
class TaishinBrokerEvent:
    timestamp_utc: str
    level: str
    kind: str
    message: str


class TaishinMasterTradeAdapter:
    """Thread-safe, strictly READ-ONLY adapter for MasterTradePy."""

    adapter_name = "TaishinMasterTradeAdapter"
    source_name = "TAISHIN_MASTERTRADE"
    READ_ONLY_ENFORCED = True  # Hard architectural lock: zero order/modify/cancel APIs.

    def __init__(
        self,
        on_state_sync: Callable[[str, dict[str, Any]], None] | None = None,
        api_factory: Callable[[Any], Any] | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._on_state_sync = on_state_sync
        self._api_factory = api_factory
        self._api: Any = None
        self._connected: bool = False
        self._is_sim: bool = True
        self._verified_status: str = "DISCONNECTED"
        self._accounts_raw: list[str] = []
        self._events: deque[TaishinBrokerEvent] = deque(maxlen=60)
        self._last_error: str | None = None
        self._last_sync_utc: str | None = None

        # Cached read-only snapshots keyed by ID/symbol
        self._orders: dict[str, dict[str, Any]] = {}
        self._executions: dict[str, dict[str, Any]] = {}
        self._inventory: dict[str, dict[str, Any]] = {}
        self._inventory_open: dict[str, dict[str, Any]] = {}
        self._basics: dict[str, dict[str, Any]] = {}

    @staticmethod
    def is_sdk_available() -> bool:
        try:
            import MasterTradePy.api  # noqa: F401

            return True
        except Exception:
            return False

    def _record_event(self, level: str, kind: str, message: str) -> None:
        safe_msg = SensitiveDataMasker.mask_text(str(message))
        with self._lock:
            self._events.appendleft(
                TaishinBrokerEvent(
                    timestamp_utc=_utc_now_iso(),
                    level=level,
                    kind=kind,
                    message=safe_msg,
                )
            )

    def _build_trader_handler(self) -> Any:
        adapter = self
        try:
            from MasterTradePy.model import Basic, Inventory, Inventory_S, MarketTrader, ReportOrder
        except Exception:
            MarketTrader = object  # type: ignore[assignment,misc]
            Basic = Inventory = Inventory_S = ReportOrder = type("_Missing", (), {})  # type: ignore[assignment]

        class _ReadOnlyMarketTrader(MarketTrader):  # type: ignore[valid-type,misc]
            """Strict read-only callback receiver (order replies ignored/logged only)."""

            def OnNewOrderReply(self, data: Any) -> None:
                adapter._record_event("WARNING", "READ_ONLY_GUARD", "收到非預期委託回覆（IMS 嚴格唯讀模式）")

            def OnChangeReply(self, data: Any) -> None:
                adapter._record_event("WARNING", "READ_ONLY_GUARD", "收到非預期改單回覆（IMS 嚴格唯讀模式）")

            def OnCancelReply(self, data: Any) -> None:
                adapter._record_event("WARNING", "READ_ONLY_GUARD", "收到非預期刪單回覆（IMS 嚴格唯讀模式）")

            def OnReport(self, data: Any) -> None:
                try:
                    if isinstance(data, ReportOrder) or hasattr(data, "order"):
                        adapter._handle_report_order(data)
                except Exception as exc:
                    adapter._record_event("ERROR", "REPORT_PARSE", f"解析回報失敗：{exc}")

            def OnReqResult(self, workID: str, data: Any) -> None:
                try:
                    if isinstance(data, Basic) or (hasattr(data, "refPrice") and hasattr(data, "symbol")):
                        adapter._handle_basic(data)
                    elif isinstance(data, Inventory) or (
                        hasattr(data, "qty") and hasattr(data, "qtyZero") and type(data).__name__ == "Inventory"
                    ):
                        adapter._handle_inventory(data, is_open=False)
                    elif isinstance(data, Inventory_S) or type(data).__name__ == "Inventory_S":
                        adapter._handle_inventory(data, is_open=True)
                except Exception as exc:
                    adapter._record_event("ERROR", "REQ_PARSE", f"解析查詢結果失敗：{exc}")

            def OnSystemEvent(self, data: Any) -> None:
                adapter._record_event("INFO", "SYSTEM_EVENT", f"系統事件：{data}")

            def OnAnnouncementEvent(self, data: Any) -> None:
                adapter._record_event("INFO", "ANNOUNCEMENT", f"券商公告：{data}")

            def OnError(self, data: Any) -> None:
                adapter._last_error = SensitiveDataMasker.mask_text(str(data))
                adapter._record_event("ERROR", "SDK_ERROR", f"錯誤：{data}")

        return _ReadOnlyMarketTrader()

    def _handle_report_order(self, data: Any) -> None:
        order_obj = getattr(data, "order", None)
        org_order = getattr(data, "orgOrder", None)
        if order_obj is None:
            return
        table_name = str(getattr(order_obj, "tableName", "") or "")
        ord_no = str(getattr(order_obj, "ordNo", "") or "")
        symbol = str(getattr(order_obj, "symbol", "") or "").strip()
        status = _map_order_status(str(getattr(order_obj, "status", "") or ""))
        price_str = _safe_dec_str(getattr(org_order, "price", None), "0") or "0"
        qty_str = _safe_dec_str(getattr(org_order, "qty", None), "0") or "0"
        cum_qty_str = _safe_dec_str(getattr(order_obj, "cumQty", None), "0") or "0"
        deal_pri_str = _safe_dec_str(getattr(order_obj, "dealPri", None))
        deal_time = str(getattr(order_obj, "lastdealTime", "") or _utc_now_iso())
        side_raw = str(getattr(org_order, "side", "") or getattr(order_obj, "side", "") or "").upper()
        side = "SELL" if "S" in side_raw else "BUY"
        last_msg = SensitiveDataMasker.mask_text(str(getattr(data, "lastMessage", "") or ""))

        with self._lock:
            self._last_sync_utc = _utc_now_iso()
            if table_name == "RPT:TwsDeal":
                exec_id = f"ts-deal-{ord_no}-{deal_time}-{cum_qty_str}"
                exec_record = {
                    "execution_id": exec_id,
                    "order_id": f"ts-ord-{ord_no}",
                    "external_order_id": ord_no,
                    "symbol": symbol,
                    "market_code": "TWSE",
                    "side": side,
                    "price": deal_pri_str or price_str,
                    "quantity": cum_qty_str,
                    "currency": "TWD",
                    "fee_status": "UNKNOWN",
                    "fee": None,
                    "tax": None,
                    "executed_at_utc": _utc_now_iso(),
                    "source": self.source_name,
                    "message": last_msg,
                }
                self._executions[exec_id] = exec_record
                self._record_event("INFO", "EXECUTION", f"成交回報 {symbol} 單號={ord_no} 成交價={exec_record['price']} 股數={cum_qty_str}")
                if self._on_state_sync:
                    self._on_state_sync("execution", exec_record)
            else:
                order_id = f"ts-ord-{ord_no or symbol}"
                order_record = {
                    "order_id": order_id,
                    "external_order_id": ord_no,
                    "symbol": symbol,
                    "market_code": "TWSE",
                    "side": side,
                    "order_price": price_str,
                    "order_quantity": qty_str,
                    "filled_quantity": cum_qty_str,
                    "avg_filled_price": deal_pri_str,
                    "currency": "TWD",
                    "status": status,
                    "trade_date": datetime.now().strftime("%Y-%m-%d"),
                    "source": self.source_name,
                    "last_message": last_msg,
                    "updated_at_utc": _utc_now_iso(),
                }
                self._orders[order_id] = order_record
                self._record_event("INFO", "ORDER", f"委託回報 {symbol} 單號={ord_no} 狀態={status} 數量={qty_str}")
                if self._on_state_sync:
                    self._on_state_sync("order", order_record)

    def _handle_inventory(self, data: Any, *, is_open: bool) -> None:
        symbol = str(getattr(data, "symbol", "") or "").strip()
        if not symbol:
            return
        qty_custody = Decimal(_safe_dec_str(getattr(data, "qty", 0), "0") or "0")
        qty_credit = Decimal(_safe_dec_str(getattr(data, "qtyCredit", 0), "0") or "0")
        qty_debit = Decimal(_safe_dec_str(getattr(data, "qtyDebit", 0), "0") or "0")
        qty_zero = Decimal(_safe_dec_str(getattr(data, "qtyZero", 0), "0") or "0")
        total_qty = qty_custody + qty_credit + qty_zero

        rec = {
            "symbol": symbol,
            "market_code": "TWSE",
            "currency": "TWD",
            "qty_custody": str(qty_custody),
            "qty_credit": str(qty_credit),
            "qty_debit": str(qty_debit),
            "qty_odd": str(qty_zero),
            "total_quantity": str(total_qty),
            "source": self.source_name,
            "updated_at_utc": _utc_now_iso(),
        }
        with self._lock:
            self._last_sync_utc = _utc_now_iso()
            if is_open:
                self._inventory_open[symbol] = rec
            else:
                self._inventory[symbol] = rec
        self._record_event(
            "INFO",
            "INVENTORY_OPEN" if is_open else "INVENTORY",
            f"{'期初' if is_open else '即時'}庫存 {symbol} 集保={qty_custody} 零股={qty_zero} 融資={qty_credit}",
        )
        if not is_open and self._on_state_sync:
            self._on_state_sync("inventory", rec)

    def _handle_basic(self, data: Any) -> None:
        symbol = str(getattr(data, "symbol", "") or "").strip()
        if not symbol:
            return
        rec = {
            "symbol": symbol,
            "ref_price": _safe_dec_str(getattr(data, "refPrice", None)),
            "rise_stop_price": _safe_dec_str(getattr(data, "riseStopPrice", None)),
            "fall_stop_price": _safe_dec_str(getattr(data, "fallStopPrice", None)),
            "updated_at_utc": _utc_now_iso(),
        }
        with self._lock:
            self._basics[symbol] = rec

    def connect(
        self,
        username: str,
        password: str,
        *,
        is_sim: bool = True,
        is_force: bool = True,
        is_event: bool = False,
    ) -> dict[str, Any]:
        """Connect to Taishin MasterTradePy and complete 2FA (CheckAccs)."""
        with self._lock:
            if self._connected and self._api is not None:
                self.disconnect()

            if self._api_factory is not None:
                trader = self._build_trader_handler()
                api = self._api_factory(trader)
                rcode_ok = 0
                rcode_not_verified = 1
                rcode_part_verified = 2
            else:
                if not self.is_sdk_available():
                    raise RuntimeError("尚未安裝 MasterTradePy 套件，請先安裝 64-bit wheel 套件。")
                from MasterTradePy.api import MasterTradeAPI
                from MasterTradePy.constant import RCode

                trader = self._build_trader_handler()
                api = MasterTradeAPI(trader)
                rcode_ok = RCode.OK
                rcode_not_verified = RCode.USER_NOT_VERIFIED
                rcode_part_verified = RCode.PART_USER_VERIFIED

            self._is_sim = is_sim
            mode_label = "線上驗證／模擬主機" if is_sim else "正式交易主機（嚴格唯讀）"
            self._record_event("INFO", "CONNECT", f"正在連線台新交易主機（{mode_label}）...")

            rc = api.Login(username, password, is_sim, is_force, is_event)
            if rc not in (rcode_ok, rcode_not_verified, rcode_part_verified):
                self._last_error = f"台新交易主機登入失敗（代碼：{rc}），請確認帳密或 API 權限。"
                self._verified_status = "LOGIN_FAILED"
                self._record_event("ERROR", "LOGIN_FAILED", self._last_error)
                try:
                    api.disClient()
                except Exception:
                    pass
                return self.status()

            if not is_sim and rc == rcode_not_verified:
                self._last_error = "帳號尚未通過台新 API 線上驗證，請先切換為「驗證主機模式」完成驗證。"
                self._verified_status = "USER_NOT_VERIFIED"
                self._record_event("WARNING", "NOT_VERIFIED", self._last_error)
                try:
                    api.disClient()
                except Exception:
                    pass
                return self.status()

            # 2FA Account Verification
            raw_accounts = list(getattr(api, "accounts", []) or [])
            check_accounts = [str(x)[4:] if len(str(x)) > 4 else str(x) for x in raw_accounts]
            rcc = api.CheckAccs(tradingAccounts=check_accounts)
            if rcc != rcode_ok:
                trade_accs_obj = getattr(api, "tradeAccs", None)
                trade_accs_list = list(trade_accs_obj.Values()) if trade_accs_obj and hasattr(trade_accs_obj, "Values") else []
                ca_codes = [
                    str(acc.CAErrCode())
                    for acc in trade_accs_list
                    if hasattr(acc, "CAErrCode")
                ]
                if not trade_accs_list:
                    detail = (
                        f"主機未回傳交易帳號清單（共 {len(check_accounts)} 筆登入帳號，tradeAccs=0）。"
                        "可能原因：驗證／交易主機正值夜間維護時段，或該模式尚未開放連線。"
                        "建議切換「正式台新主機」測試，或先測試步驟 3「即時行情主機」。"
                    )
                elif any(c not in ("0", "CAErrCode.ERR_Success") for c in ca_codes):
                    detail = (
                        f"Windows 本機電子憑證驗證失敗（CAErrCode={','.join(ca_codes)}）。"
                        "請確認已於本機 Windows 安裝有效的台新電腦版電子憑證（手機 PhoneEZ 憑證無法直接供電腦 API 使用）。"
                    )
                else:
                    detail = f"雙因子認證（CheckAccs）未通過（代碼：{rcc}，登入帳號數={len(check_accounts)}，主機帳號數={len(trade_accs_list)}）。"
                self._last_error = detail
                self._verified_status = "2FA_FAILED"
                self._record_event("ERROR", "2FA_FAILED", self._last_error)
                try:
                    api.disClient()
                except Exception:
                    pass
                return self.status()

            self._api = api
            self._connected = True
            self._last_error = None
            acc_list = list(getattr(api, "aAccList", []) or check_accounts)
            self._accounts_raw = [str(a) for a in acc_list]
            if rc == rcode_ok:
                self._verified_status = "VERIFIED"
            elif rc == rcode_part_verified:
                self._verified_status = "PART_VERIFIED"
            else:
                self._verified_status = "SIM_UNVERIFIED"

            self._record_event(
                "INFO",
                "CONNECTED",
                f"台新交易主機連線成功（{mode_label}），狀態={self._verified_status}，已認證帳號數={len(self._accounts_raw)}",
            )
            return self.status()

    def disconnect(self) -> dict[str, Any]:
        with self._lock:
            if self._api is not None:
                try:
                    self._api.disClient()
                except Exception as exc:
                    self._record_event("WARNING", "DISCONNECT", f"斷線時發生警告：{exc}")
            self._api = None
            self._connected = False
            self._verified_status = "DISCONNECTED"
            self._record_event("INFO", "DISCONNECTED", "已安全中斷台新交易主機連線")
            return self.status()

    def sync_all_readonly(self, account_index: int | None = None) -> dict[str, Any]:
        """Execute strictly read-only queries: orders, deals, current inventory, opening inventory."""
        with self._lock:
            if not self._connected or self._api is None:
                raise RuntimeError("尚未連線至台新交易主機，請先完成連線。")
            if not self._accounts_raw:
                raise RuntimeError("未取得可用的台新交易帳號清單。")

            targets = (
                [self._accounts_raw[account_index]]
                if account_index is not None and 0 <= account_index < len(self._accounts_raw)
                else list(self._accounts_raw)
            )
            triggered: list[str] = []
            for acc in targets:
                self._api.QryRepAll(acc)
                self._api.QryRepDeal(acc)
                if not self._is_sim:
                    self._api.ReqInventoryOpen(acc)
                    self._api.ReqInventoryRayinTotal(acc)
                triggered.append(mask_account_no(acc))

            self._last_sync_utc = _utc_now_iso()
            self._record_event(
                "INFO",
                "SYNC_TRIGGERED",
                f"已送出唯讀查詢（委託／成交{'／期初與即時庫存' if not self._is_sim else '，驗證主機不含庫存'}），帳號：{', '.join(triggered)}",
            )
            return {
                "synced_accounts": triggered,
                "is_sim": self._is_sim,
                "orders_count": len(self._orders),
                "executions_count": len(self._executions),
                "inventory_count": len(self._inventory),
                "synced_at_utc": self._last_sync_utc,
            }

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "adapter": self.adapter_name,
                "sdk_installed": self.is_sdk_available(),
                "read_only_enforced": self.READ_ONLY_ENFORCED,
                "connected": self._connected,
                "is_sim": self._is_sim,
                "verified_status": self._verified_status,
                "accounts": [
                    {"index": idx, "masked_account": mask_account_no(acc)}
                    for idx, acc in enumerate(self._accounts_raw)
                ],
                "orders_count": len(self._orders),
                "executions_count": len(self._executions),
                "inventory_count": len(self._inventory),
                "inventory_open_count": len(self._inventory_open),
                "inventory": list(self._inventory.values()),
                "orders": list(self._orders.values()),
                "executions": list(self._executions.values()),
                "last_error": self._last_error,
                "last_sync_utc": self._last_sync_utc,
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
