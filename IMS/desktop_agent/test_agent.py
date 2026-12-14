import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent import DesktopNotificationAgent, ToastPayload, compute_reconnect_backoff, validate_localhost_ws_url


def test_desktop_agent_enforces_localhost_and_handles_toast_ack() -> None:
    with pytest.raises(ValueError):
        validate_localhost_ws_url("ws://192.168.1.50:8000/ws/v1/desktop-agent")

    displayed: list[ToastPayload] = []
    agent = DesktopNotificationAgent(
        ws_url="ws://127.0.0.1:8000/ws/v1/desktop-agent",
        shared_secret="local-test-secret",
        presenter=lambda p: (displayed.append(p) or True),
    )
    assert "X-IMS-Desktop-Agent-Secret" in agent.build_auth_headers()

    ack_raw = agent.handle_frame(
        json.dumps(
            {
                "type": "desktop.toast",
                "delivery_id": "del-42",
                "title": "[MOCK] [IMS] 買進成交 2330",
                "body": "詳情請登入 IMS 查看",
                "priority": "CRITICAL",
            }
        )
    )
    assert ack_raw is not None
    ack = json.loads(ack_raw)
    assert ack == {"type": "desktop.toast.ack", "delivery_id": "del-42", "displayed": True}
    assert len(displayed) == 1 and displayed[0].delivery_id == "del-42"

    assert compute_reconnect_backoff(1) == 5
    assert compute_reconnect_backoff(2) == 10
    assert compute_reconnect_backoff(10) == 120
