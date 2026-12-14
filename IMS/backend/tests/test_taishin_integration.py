"""Automated security & workflow tests for Taishin MasterTradePy + PY_TradeD read-only integration."""

from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient

from ims.adapters.brokers.taishin_broker import TaishinMasterTradeAdapter
from ims.adapters.market_data.taishin_quote import TaishinQuoteAdapter
from ims.config import load_settings
from ims.infrastructure.security.secret_store import InMemorySecretStore
from ims.main import create_app


class _FakeMasterTradeAPI:
    def __init__(self, trader: object) -> None:
        self.trader = trader
        self.accounts = ["98001234567"]
        self.aAccList = ["1234567"]
        self.logged_in = False
        self.queried: list[str] = []

    def Login(self, username: str, password: str, is_sim: bool, is_force: bool, is_event: bool) -> int:
        if username == "A123456789" and password == "SecretPass99":
            self.logged_in = True
            return 0
        return 99

    def CheckAccs(self, tradingAccounts: list[str]) -> int:
        return 0 if tradingAccounts == ["1234567"] else 99

    def QryRepAll(self, account: str) -> None:
        self.queried.append(f"orders:{account}")

    def QryRepDeal(self, account: str) -> None:
        self.queried.append(f"deals:{account}")

    def ReqInventoryOpen(self, account: str) -> str:
        self.queried.append(f"inv_open:{account}")
        return "qid-open"

    def ReqInventoryRayinTotal(self, account: str) -> str:
        self.queried.append(f"inv:{account}")
        # Simulate Inventory callback
        class Inventory:
            symbol = "2330"
            qty = 2000
            qtyCredit = 0
            qtyDebit = 0
            qtyZero = 50

        self.trader.OnReqResult("qid-inv", Inventory())  # type: ignore[attr-defined]
        return "qid-inv"

    def disClient(self) -> None:
        self.logged_in = False


class _FakeSolD:
    def __init__(self, mdm: object, pypath: str) -> None:
        self.mdm = mdm
        self.pypath = pypath
        self.connected = False
        self.subs: list[tuple[str, str]] = []

    def Set_OnLogEvent(self, func: object) -> None:
        pass

    def Set_OnInterruptEvent(self, func: object) -> None:
        pass

    def Set_OnAnnouncementEvent_DAPI(self, func: object) -> None:
        pass

    def Set_OnSystemEvent_DAPI(self, func: object) -> None:
        pass

    def Set_OnLoginResultEvent_DAPI(self, func: object) -> None:
        pass

    def Set_OnVerifiedEvent_DAPI(self, func: object) -> None:
        pass

    def Set_OnUpdateBasic_DAPI(self, func: object) -> None:
        pass

    def Set_OnMatch_DAPI(self, func: object) -> None:
        pass

    def Login(self, username: str, password: str, exchange: str, is_sim: bool) -> int:
        if username == "A123456789" and password == "SecretPass99":
            self.connected = True
            return 0
        return 99

    def IsConnect(self) -> bool:
        return self.connected

    def Subscribe(self, exchange: str, symbol: str) -> int:
        self.subs.append((exchange, symbol))
        # Simulate live tick
        tick = SimpleNamespace(
            Symbol=symbol,
            MatchPrice="1050.0",
            MatchQty="10",
            TotalMatchQty="12000",
            OpenPrice="1040.0",
            DayHigh="1055.0",
            DayLow="1035.0",
            RefPrice="1045.0",
            BuyPrice="[1045]",
            SellPrice="[1050]",
            MatchTime="09:05:00",
        )
        self.mdm.OnMatch(tick)  # type: ignore[attr-defined]
        return 0

    def Unsubscribe(self, exchange: str, symbol: str) -> int:
        return 0

    def DisConnect(self) -> int:
        self.connected = False
        return 0


def test_taishin_adapters_strictly_read_only() -> None:
    forbidden = ("new_order", "NewOrder", "change_order", "ChangeOrderQty", "ChangeOrderPrice", "cancel_order")
    for attr in forbidden:
        assert not hasattr(TaishinMasterTradeAdapter, attr)
        assert not hasattr(TaishinQuoteAdapter, attr)
    assert TaishinMasterTradeAdapter.READ_ONLY_ENFORCED is True
    assert TaishinQuoteAdapter.READ_ONLY_ENFORCED is True
    assert TaishinMasterTradeAdapter.is_sdk_available() is True
    assert TaishinQuoteAdapter.is_sdk_available() is True
    assert TaishinQuoteAdapter.solace_config_path().is_file()


def test_taishin_api_credentials_broker_and_quote_flow() -> None:
    app = create_app(load_settings(env="mock"))
    app.state.secret_store = InMemorySecretStore()
    app.state.taishin_broker._api_factory = _FakeMasterTradeAPI
    app.state.taishin_quote._sol_factory = _FakeSolD

    client = TestClient(app)
    # Setup owner session & CSRF token
    setup_res = client.post("/api/v1/auth/setup", json={"username": "owner", "password": "OwnerPassword123!"})
    assert setup_res.status_code == 201
    csrf = setup_res.json()["data"]["csrf_token"]
    headers = {"X-CSRF-Token": csrf}

    # 1. Save credentials -> password never echoed, username masked
    cred_res = client.post(
        "/api/v1/taishin/credentials",
        json={"username": "A123456789", "password": "SecretPass99"},
        headers=headers,
    )
    assert cred_res.status_code == 200
    assert "SecretPass99" not in cred_res.text
    assert cred_res.json()["data"]["masked_username"] == "A1******89"

    # 2. Connect broker using stored credentials (live read-only mode)
    conn_res = client.post(
        "/api/v1/taishin/broker/connect",
        json={"use_stored_credentials": True, "is_sim": False},
        headers=headers,
    )
    assert conn_res.status_code == 200
    assert conn_res.json()["data"]["connected"] is True
    assert conn_res.json()["data"]["accounts"][0]["masked_account"] == "****4567"

    # 3. Trigger read-only sync -> inventory synced into adapter & IMS positions
    sync_res = client.post("/api/v1/taishin/broker/sync", json={}, headers=headers)
    assert sync_res.status_code == 200
    assert sync_res.json()["data"]["inventory_count"] == 1

    # 4. Connect quote & subscribe 2330 -> updates live quote & position market price
    q_conn = client.post(
        "/api/v1/taishin/quote/connect",
        json={"use_stored_credentials": True, "exchange": "TWS", "is_sim": False},
        headers=headers,
    )
    assert q_conn.status_code == 200
    assert q_conn.json()["data"]["connected"] is True

    sub_res = client.post("/api/v1/taishin/quote/subscribe", json={"symbols": ["2330"]}, headers=headers)
    assert sub_res.status_code == 200
    assert "2330" in sub_res.json()["data"]["subscribed"]
    assert app.state.runtime.quotes["2330"]["last_price"] == "1050.0"

    # 5. Clear credentials & disconnect
    del_res = client.delete("/api/v1/taishin/credentials", headers=headers)
    assert del_res.status_code == 200
    st = client.get("/api/v1/taishin/status").json()["data"]
    assert st["security"]["has_stored_credentials"] is False
    assert client.post("/api/v1/taishin/broker/disconnect", headers=headers).status_code == 200
    assert client.post("/api/v1/taishin/quote/disconnect", headers=headers).status_code == 200
