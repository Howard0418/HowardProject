"""Telegram 影片下載管理器 — 獨立桌面視窗 + 系統匣背景常駐啟動器。"""

from __future__ import annotations

import os
from pathlib import Path
import socket
import sys
import threading
import time

from PIL import Image, ImageDraw
import pystray
import uvicorn
import webview

# 在 pythonw.exe / PyInstaller --noconsole 模式下避免 stdout/stderr 為 None 造成例外
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import web_app  # noqa: E402


def find_free_port(preferred: int = 8766) -> int:
    """優先嘗試 preferred 連接埠，若被佔用則改用系統分配的可用埠。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if sock.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_server(port: int, timeout: float = 10.0) -> None:
    """等待本機 FastAPI 伺服器就緒。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.1)


def create_tray_image() -> Image.Image:
    """產生系統匣圖示（若有 app.ico 則優先載入）。"""
    ico_path = web_app.BUNDLE_DIR / "app.ico"
    if ico_path.exists():
        try:
            return Image.open(ico_path)
        except OSError:
            pass
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, 60, 60], radius=14, fill=(14, 165, 233, 255))
    draw.polygon([(24, 19), (24, 45), (46, 32)], fill=(255, 255, 255, 255))
    return img


def format_tray_status() -> tuple[str, str, str]:
    """從記憶體讀取目前下載進度與檔名，產生系統匣 Tooltip 與選單文字。"""
    job = web_app.manager.job
    queue_len = len(web_app.manager.queue)
    phase = job.get("phase", "idle")
    running = bool(job.get("running"))
    done_v = int(job.get("completed_videos") or 0)
    total_v = int(job.get("total_videos") or 0)
    cur_b = int(job.get("current_bytes") or 0)
    tot_b = int(job.get("total_bytes") or 0)
    speed_bps = int(job.get("speed_bps") or 0)
    eta_sec = int(job.get("eta_seconds") or 0)
    cur_file = str(job.get("current_file") or "")
    channel_name = str(job.get("channel_name") or "")

    file_pct = int((cur_b / tot_b) * 100) if tot_b > 0 else 0
    speed_mb = speed_bps / (1024 * 1024)
    speed_str = f" · {speed_mb:.1f} MB/s" if speed_bps > 0 else ""
    eta_str = f" · 剩 {eta_sec // 60}:{eta_sec % 60:02d}" if eta_sec > 0 else ""
    queue_suffix = f" · 排隊 {queue_len}" if queue_len > 0 else ""

    if running and phase == "downloading":
        status_line = f"狀態：下載中 {done_v}/{total_v}{speed_str}{eta_str}{queue_suffix}"
        short_name = (cur_file[:38] + "...") if len(cur_file) > 41 else (cur_file or "準備中")
        file_line = f"檔案：{short_name} ({file_pct}%)"
        tooltip = f"下載中 {done_v}/{total_v} ({file_pct}%{speed_str})\n{short_name}"
    elif running and phase == "scanning":
        status_line = f"狀態：掃描中（{channel_name or '準備中'}）{queue_suffix}"
        file_line = "檔案：正在掃描影片清單..."
        tooltip = f"掃描中：{channel_name or '準備中'}"
    elif phase == "done":
        status_line = f"狀態：已完成 {done_v}/{total_v}{queue_suffix}"
        file_line = "檔案：目前無進行中檔案"
        tooltip = f"Telegram 影片下載管理器（已完成 {done_v}/{total_v}）"
    elif phase == "stopped":
        status_line = "狀態：已手動停止"
        file_line = "檔案：目前無進行中檔案"
        tooltip = "Telegram 影片下載管理器（已停止）"
    else:
        status_line = "狀態：待命中"
        file_line = "檔案：目前無進行中檔案"
        tooltip = "Telegram 影片下載管理器（待命中）"

    return tooltip[:120], status_line, file_line


def main() -> None:
    port = find_free_port(8766)
    config = uvicorn.Config(
        web_app.app,
        host="127.0.0.1",
        port=port,
        log_config=None,
        log_level="warning",
    )
    server = uvicorn.Server(config)
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()
    wait_for_server(port)

    state = {"exiting": False}
    tray_icon: pystray.Icon | None = None

    window = webview.create_window(
        title="Telegram 影片下載管理器",
        url=f"http://127.0.0.1:{port}",
        width=1280,
        height=840,
        min_size=(960, 640),
    )

    def show_window(_icon=None, _item=None) -> None:
        window.show()
        window.restore()

    def hide_window(_icon=None, _item=None) -> None:
        window.hide()

    def quit_app(_icon=None, _item=None) -> None:
        state["exiting"] = True
        if tray_icon is not None:
            tray_icon.stop()
        server.should_exit = True
        try:
            window.destroy()
        except Exception:
            pass

    def on_closing() -> bool:
        if state["exiting"]:
            return True
        window.hide()
        return False

    window.events.closing += on_closing

    tray_menu = pystray.Menu(
        pystray.MenuItem(lambda _item: format_tray_status()[1], lambda: None, enabled=False),
        pystray.MenuItem(lambda _item: format_tray_status()[2], lambda: None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("顯示管理視窗", show_window, default=True),
        pystray.MenuItem("隱藏至系統匣", hide_window),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("結束程式", quit_app),
    )
    tray_icon = pystray.Icon(
        "TelegramVideoDownloader",
        create_tray_image(),
        "Telegram 影片下載管理器（待命中）",
        tray_menu,
    )
    threading.Thread(target=tray_icon.run, daemon=True).start()

    def on_notify(title: str, message: str) -> None:
        try:
            tray_icon.notify(message, title)
        except Exception:
            pass

    web_app.manager.notify_callback = on_notify

    def update_tray_loop() -> None:
        last_tip = ""
        while not state["exiting"]:
            tip, _, _ = format_tray_status()
            if tip != last_tip:
                tray_icon.title = tip
                last_tip = tip
            time.sleep(1.0)

    threading.Thread(target=update_tray_loop, daemon=True).start()

    try:
        webview.start()
    finally:
        state["exiting"] = True
        if tray_icon is not None:
            tray_icon.stop()
        server.should_exit = True


if __name__ == "__main__":
    main()
