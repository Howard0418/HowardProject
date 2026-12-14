"""Unit tests for IMS Control Hub SiteRegistry, free-port detection & hot backup."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from control_hub import SiteRegistry, execute_hot_backup, find_free_port


def test_site_registry_add_persist_and_remove(tmp_path: Path) -> None:
    reg = SiteRegistry(tmp_path / "sites.json")
    initial = reg.load()
    assert len(initial) >= 3
    assert initial[0].is_ims is True

    updated = reg.add_site("我的其他系統", "http://127.0.0.1:9000")
    assert any(s.name == "我的其他系統" and s.url == "http://127.0.0.1:9000" for s in updated)

    reloaded = reg.load()
    assert len(reloaded) == len(updated)

    # IMS primary entry cannot be deleted; custom entry can be deleted
    after_protect = reg.remove_site(0)
    assert after_protect[0].is_ims is True

    after_del = reg.remove_site(len(after_protect) - 1)
    assert all(s.name != "我的其他系統" for s in after_del)

    with pytest.raises(ValueError):
        reg.add_site("無效網址", "ftp://invalid")


def test_control_hub_hot_backup_and_free_port(tmp_path: Path) -> None:
    port = find_free_port(preferred=8110, max_scan=20)
    assert 8110 <= port <= 8130

    summary = execute_hot_backup(
        db_path=tmp_path / "ims_mock.db",
        backup_dir=tmp_path / "backups",
        environment="mock",
    )
    assert "SHA-256:" in summary
    assert len(list((tmp_path / "backups").glob("*.sqlite3"))) == 1
