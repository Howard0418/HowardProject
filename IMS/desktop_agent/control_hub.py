"""IMS Control Hub — Windows Desktop One-Click Control Panel & Multi-Site Switcher.

Features:
- Start / Stop IMS Core strictly on 127.0.0.1 in MOCK read-only mode (auto-selects free port).
- Multi-site quick switcher (persisted in data/control_hub_sites.json) to jump between IMS and other websites.
- One-click SQLite WAL hot backup (MOD-21 BackupRestoreService, excludes secrets, SHA-256 verified).
- Open user guide, open backup folder, create Desktop shortcut (on explicit user click), live timestamped log.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_SRC = REPO_ROOT / "backend" / "src"
if str(BACKEND_SRC) not in sys.path:
    sys.path.insert(0, str(BACKEND_SRC))

DATA_DIR = REPO_ROOT / "data"
BACKUP_DIR = REPO_ROOT / "backups"
LOG_DIR = REPO_ROOT / "logs"
PID_FILE = DATA_DIR / "ims_launcher.pid"
URL_FILE = DATA_DIR / "ims_launcher.url"
SITES_FILE = DATA_DIR / "control_hub_sites.json"
USER_GUIDE_PATH = REPO_ROOT / "docs" / "user-guide.md"
PYTHON_EXE = REPO_ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
FRONTEND_DIST_INDEX = REPO_ROOT / "frontend" / "dist" / "index.html"
CONTROL_HUB_BAT = REPO_ROOT / "IMS控制台.bat"


@dataclass
class SiteEntry:
    name: str
    url: str
    is_ims: bool = False


DEFAULT_SITES: list[SiteEntry] = [
    SiteEntry(name="IMS 投資監控系統", url="http://127.0.0.1:8010", is_ims=True),
    SiteEntry(name="Volton Ops Hub (本機 8088)", url="http://127.0.0.1:8088", is_ims=False),
    SiteEntry(name="台新證券官網", url="https://www.tssco.com.tw/", is_ims=False),
]


class SiteRegistry:
    """Persists user-managed website switcher list in data/control_hub_sites.json."""

    def __init__(self, path: Path = SITES_FILE) -> None:
        self._path = path

    def load(self) -> list[SiteEntry]:
        if not self._path.is_file():
            return [SiteEntry(**asdict(s)) for s in DEFAULT_SITES]
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            items = [
                SiteEntry(
                    name=str(item["name"]).strip(),
                    url=str(item["url"]).strip(),
                    is_ims=bool(item.get("is_ims", False)),
                )
                for item in raw
                if isinstance(item, dict) and item.get("name") and item.get("url")
            ]
            return items or [SiteEntry(**asdict(s)) for s in DEFAULT_SITES]
        except Exception:  # noqa: BLE001
            return [SiteEntry(**asdict(s)) for s in DEFAULT_SITES]

    def save(self, sites: list[SiteEntry]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(s) for s in sites]
        self._path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def add_site(self, name: str, url: str) -> list[SiteEntry]:
        clean_name = name.strip()
        clean_url = url.strip()
        if not clean_name:
            raise ValueError("網站名稱不可為空")
        if not (clean_url.startswith("http://") or clean_url.startswith("https://")):
            raise ValueError("網址必須以 http:// 或 https:// 開頭")
        sites = self.load()
        sites.append(SiteEntry(name=clean_name, url=clean_url, is_ims=False))
        self.save(sites)
        return sites

    def remove_site(self, index: int) -> list[SiteEntry]:
        sites = self.load()
        if 0 <= index < len(sites) and not sites[index].is_ims:
            sites.pop(index)
            self.save(sites)
        return sites


def is_port_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def find_free_port(preferred: int = 8010, max_scan: int = 20) -> int:
    for p in range(preferred, preferred + max_scan + 1):
        if is_port_free(p):
            return p
    raise RuntimeError(f"找不到可用本機連接埠（{preferred}–{preferred + max_scan} 皆被佔用）")


def check_health_live(base_url: str, timeout: float = 1.5) -> bool:
    try:
        with urllib.request.urlopen(f"{base_url.rstrip('/')}/api/v1/health/live", timeout=timeout) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("status") == "ok"
    except Exception:  # noqa: BLE001
        return False


def read_saved_pid(pid_file: Path = PID_FILE) -> int | None:
    if not pid_file.is_file():
        return None
    try:
        raw = pid_file.read_text(encoding="ascii").strip()
        return int(raw) if raw.isdigit() else None
    except Exception:  # noqa: BLE001
        return None


def is_pid_alive(pid: int | None) -> bool:
    if not pid or pid <= 0:
        return False
    if os.name == "nt":
        try:
            res = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                capture_output=True,
                text=True,
                timeout=3,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return str(pid) in res.stdout
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def execute_hot_backup(
    db_path: Path = DATA_DIR / "ims_mock.db",
    backup_dir: Path = BACKUP_DIR,
    environment: str = "mock",
) -> str:
    """Run MOD-21 WAL-safe hot backup; initializes an empty verified SQLite WAL file if first-run DB absent."""
    from ims.application.backup import BackupRestoreService
    from ims.infrastructure.persistence.database import Base, build_sqlite_engine

    backup_dir.mkdir(parents=True, exist_ok=True)
    if not db_path.is_file():
        engine = build_sqlite_engine(db_path)
        Base.metadata.create_all(engine)
        engine.dispose()

    svc = BackupRestoreService(environment=environment)
    artifact = svc.create_backup(db_path, backup_dir, trigger_mode="CONTROL_HUB")
    return f"{artifact.file_name} (SHA-256: {artifact.sha256_checksum[:12]}..., {artifact.file_size_bytes} bytes)"


def launch_gui() -> None:
    import tkinter as tk
    from tkinter import messagebox, simpledialog

    # Enable crisp DPI scaling on Windows
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass

    class ImsControlHubApp:
        def __init__(self, root: tk.Tk) -> None:
            self.root = root
            self.root.title("IMS Control Hub — 個人投資監控中樞")
            self.root.geometry("620x780")
            self.root.minsize(560, 700)
            self.root.configure(bg="#f1f5f9")

            self.registry = SiteRegistry()
            self.sites: list[SiteEntry] = self.registry.load()
            self.running = False
            self.current_pid: int | None = None
            self.current_port: int = 8010
            self.current_url: str = f"http://127.0.0.1:{self.current_port}"
            self.busy = False

            self._build_ui()
            self._detect_existing_service()
            self._log("控制面板已就緒。點選上方按鈕即可一鍵啟動 IMS，或於下方切換其他網站。")
            self._schedule_status_poll()

        def _build_ui(self) -> None:
            # 1. Top Dark Navy Header
            header = tk.Frame(self.root, bg="#0f172a", padx=22, pady=16)
            header.pack(fill="x")
            tk.Label(
                header,
                text="IMS Control Hub",
                bg="#0f172a",
                fg="#ffffff",
                font=("Segoe UI", 18, "bold"),
                anchor="w",
            ).pack(fill="x")
            tk.Label(
                header,
                text="個人投資即時監控中樞・桌面一鍵控制面板（MOCK 唯讀｜NT$0）",
                bg="#0f172a",
                fg="#94a3b8",
                font=("Microsoft JhengHei UI", 9),
                anchor="w",
            ).pack(fill="x", pady=(2, 0))

            body = tk.Frame(self.root, bg="#f1f5f9", padx=18, pady=14)
            body.pack(fill="both", expand=True)

            # 2. Status Card
            status_card = tk.Frame(body, bg="#ffffff", highlightbackground="#e2e8f0", highlightthickness=1, padx=16, pady=14)
            status_card.pack(fill="x", pady=(0, 12))

            top_row = tk.Frame(status_card, bg="#ffffff")
            top_row.pack(fill="x", pady=(0, 10))

            self.dot_label = tk.Label(top_row, text="●", bg="#ffffff", fg="#94a3b8", font=("Segoe UI", 13))
            self.dot_label.pack(side="left")
            self.status_text = tk.Label(
                top_row,
                text=" 服務已停止（僅本機模式）",
                bg="#ffffff",
                fg="#334155",
                font=("Microsoft JhengHei UI", 11, "bold"),
            )
            self.status_text.pack(side="left")

            tk.Label(
                top_row,
                text="v0.1.0-mock",
                bg="#f1f5f9",
                fg="#475569",
                font=("Consolas", 9),
                padx=8,
                pady=3,
            ).pack(side="right")

            info_box = tk.Frame(status_card, bg="#f8fafc", padx=12, pady=10)
            info_box.pack(fill="x")

            url_row = tk.Frame(info_box, bg="#f8fafc")
            url_row.pack(fill="x")
            tk.Label(url_row, text="本機網址：", bg="#f8fafc", fg="#475569", font=("Microsoft JhengHei UI", 9)).pack(side="left")
            self.url_value_label = tk.Label(
                url_row,
                text=self.current_url,
                bg="#f8fafc",
                fg="#2563eb",
                font=("Consolas", 10, "bold"),
                cursor="hand2",
            )
            self.url_value_label.pack(side="left")
            self.url_value_label.bind("<Button-1>", lambda _e: self._open_ims_browser())

            tk.Button(
                url_row,
                text="複製網址",
                command=self._copy_url,
                bg="#e2e8f0",
                fg="#1e293b",
                relief="flat",
                padx=10,
                pady=3,
                font=("Microsoft JhengHei UI", 9),
                cursor="hand2",
            ).pack(side="right")

            port_row = tk.Frame(info_box, bg="#f8fafc")
            port_row.pack(fill="x", pady=(6, 0))
            tk.Label(
                port_row,
                text="偏好連接埠（自動避開 8000 / 8088 衝突）：",
                bg="#f8fafc",
                fg="#475569",
                font=("Microsoft JhengHei UI", 9),
            ).pack(side="left")
            self.port_var = tk.StringVar(value=str(self.current_port))
            tk.Spinbox(
                port_row,
                from_=8001,
                to=9999,
                textvariable=self.port_var,
                width=7,
                font=("Consolas", 9),
            ).pack(side="left", padx=(4, 0))
            tk.Label(
                port_row,
                text="🔒 僅綁定 127.0.0.1",
                bg="#f8fafc",
                fg="#0f766e",
                font=("Microsoft JhengHei UI", 8, "bold"),
            ).pack(side="right")

            # 3. Primary Hero Action Button
            self.hero_btn = tk.Button(
                body,
                text="▶  一鍵啟動 IMS 並開啟系統網頁",
                command=self._on_hero_click,
                bg="#1d4ed8",
                fg="#ffffff",
                activebackground="#1e40af",
                activeforeground="#ffffff",
                relief="flat",
                font=("Microsoft JhengHei UI", 11, "bold"),
                pady=12,
                cursor="hand2",
            )
            self.hero_btn.pack(fill="x", pady=(0, 10))

            # 4. Secondary Row: Open Web | Safe Stop
            row2 = tk.Frame(body, bg="#f1f5f9")
            row2.pack(fill="x", pady=(0, 10))
            row2.columnconfigure(0, weight=1, uniform="r2")
            row2.columnconfigure(1, weight=1, uniform="r2")

            tk.Button(
                row2,
                text="🌐  開啟 IMS 系統網頁",
                command=self._open_ims_browser,
                bg="#ffffff",
                fg="#1d4ed8",
                highlightbackground="#334155",
                relief="solid",
                bd=1,
                font=("Microsoft JhengHei UI", 10),
                pady=8,
                cursor="hand2",
            ).grid(row=0, column=0, sticky="ew", padx=(0, 6))

            tk.Button(
                row2,
                text="⏹  安全停止服務",
                command=self._stop_service,
                bg="#ffffff",
                fg="#dc2626",
                highlightbackground="#334155",
                relief="solid",
                bd=1,
                font=("Microsoft JhengHei UI", 10),
                pady=8,
                cursor="hand2",
            ).grid(row=0, column=1, sticky="ew", padx=(6, 0))

            # 5. Teal Hot Backup Button
            tk.Button(
                body,
                text="💾  立即執行安全熱備份（免停機，自動完整性驗證）",
                command=self._run_backup_async,
                bg="#117a73",
                fg="#ffffff",
                activebackground="#0f6660",
                activeforeground="#ffffff",
                relief="flat",
                font=("Microsoft JhengHei UI", 10, "bold"),
                pady=10,
                cursor="hand2",
            ).pack(fill="x", pady=(0, 10))

            # 6. Utility Row (3 buttons)
            row3 = tk.Frame(body, bg="#f1f5f9")
            row3.pack(fill="x", pady=(0, 12))
            for idx in range(3):
                row3.columnconfigure(idx, weight=1, uniform="r3")

            tk.Button(
                row3,
                text="📖 開啟操作手冊",
                command=self._open_user_guide,
                bg="#ffffff",
                fg="#1e293b",
                relief="solid",
                bd=1,
                font=("Microsoft JhengHei UI", 9),
                pady=7,
                cursor="hand2",
            ).grid(row=0, column=0, sticky="ew", padx=(0, 5))

            tk.Button(
                row3,
                text="📁 備份資料夾",
                command=self._open_backup_dir,
                bg="#ffffff",
                fg="#1e293b",
                relief="solid",
                bd=1,
                font=("Microsoft JhengHei UI", 9),
                pady=7,
                cursor="hand2",
            ).grid(row=0, column=1, sticky="ew", padx=5)

            tk.Button(
                row3,
                text="📌 建立桌面捷徑",
                command=self._create_desktop_shortcut,
                bg="#ffffff",
                fg="#1e293b",
                relief="solid",
                bd=1,
                font=("Microsoft JhengHei UI", 9),
                pady=7,
                cursor="hand2",
            ).grid(row=0, column=2, sticky="ew", padx=(5, 0))

            # 7. Multi-Site Quick Switcher Card (User requested switching between multiple sites!)
            sites_card = tk.Frame(body, bg="#ffffff", highlightbackground="#e2e8f0", highlightthickness=1, padx=14, pady=12)
            sites_card.pack(fill="x", pady=(0, 12))

            sites_header = tk.Frame(sites_card, bg="#ffffff")
            sites_header.pack(fill="x", pady=(0, 8))
            tk.Label(
                sites_header,
                text="常用網站快速切換（點選按鈕立即切換瀏覽器頁面）",
                bg="#ffffff",
                fg="#0f172a",
                font=("Microsoft JhengHei UI", 9, "bold"),
            ).pack(side="left")

            tk.Button(
                sites_header,
                text="＋ 新增網站",
                command=self._prompt_add_site,
                bg="#eff6ff",
                fg="#1d4ed8",
                relief="flat",
                padx=8,
                pady=2,
                font=("Microsoft JhengHei UI", 8, "bold"),
                cursor="hand2",
            ).pack(side="right")

            self.sites_container = tk.Frame(sites_card, bg="#ffffff")
            self.sites_container.pack(fill="x")
            self._render_site_buttons()

            # 8. Live Operation Log Card
            log_card = tk.Frame(body, bg="#ffffff", highlightbackground="#e2e8f0", highlightthickness=1, padx=14, pady=10)
            log_card.pack(fill="both", expand=True)

            tk.Label(
                log_card,
                text="即時操作紀錄",
                bg="#ffffff",
                fg="#334155",
                font=("Microsoft JhengHei UI", 9, "bold"),
                anchor="w",
            ).pack(fill="x", pady=(0, 6))

            self.log_text = tk.Text(
                log_card,
                height=7,
                bg="#f8fafc",
                fg="#334155",
                relief="flat",
                font=("Consolas", 9),
                state="disabled",
                wrap="word",
            )
            self.log_text.pack(fill="both", expand=True)

        def _render_site_buttons(self) -> None:
            for child in self.sites_container.winfo_children():
                child.destroy()

            for idx, site in enumerate(self.sites):
                row = tk.Frame(self.sites_container, bg="#f8fafc", padx=8, pady=5)
                row.pack(fill="x", pady=3)

                target_url = self.current_url if site.is_ims else site.url
                badge = "本系統" if site.is_ims else "切換網站"
                badge_bg = "#dcfce7" if site.is_ims else "#e0f2fe"
                badge_fg = "#166534" if site.is_ims else "#075985"

                tk.Label(
                    row,
                    text=badge,
                    bg=badge_bg,
                    fg=badge_fg,
                    font=("Microsoft JhengHei UI", 8, "bold"),
                    padx=6,
                    pady=2,
                ).pack(side="left", padx=(0, 8))

                tk.Label(
                    row,
                    text=f"{site.name}  ({target_url})",
                    bg="#f8fafc",
                    fg="#1e293b",
                    font=("Microsoft JhengHei UI", 9),
                    anchor="w",
                ).pack(side="left", fill="x", expand=True)

                if not site.is_ims:
                    tk.Button(
                        row,
                        text="✕",
                        command=lambda i=idx: self._remove_site(i),
                        bg="#f8fafc",
                        fg="#94a3b8",
                        relief="flat",
                        padx=6,
                        cursor="hand2",
                    ).pack(side="right", padx=(4, 0))

                tk.Button(
                    row,
                    text="切換開啟",
                    command=lambda s=site: self._open_site(s),
                    bg="#1e293b",
                    fg="#ffffff",
                    relief="flat",
                    padx=10,
                    pady=3,
                    font=("Microsoft JhengHei UI", 8, "bold"),
                    cursor="hand2",
                ).pack(side="right")

        def _log(self, message: str) -> None:
            ts = datetime.now().strftime("%H:%M:%S")
            line = f"[{ts}] {message}\n"
            self.log_text.configure(state="normal")
            self.log_text.insert("end", line)
            self.log_text.see("end")
            self.log_text.configure(state="disabled")

        def _update_status_ui(self, running: bool) -> None:
            self.running = running
            self.url_value_label.configure(text=self.current_url)
            if running:
                self.dot_label.configure(fg="#16a34a")
                self.status_text.configure(text=" 服務運作中（僅本機連線）", fg="#166534")
                self.hero_btn.configure(
                    text="▶  服務已啟動・立即開啟系統網頁",
                    bg="#16a34a",
                    activebackground="#15803d",
                )
            else:
                self.dot_label.configure(fg="#94a3b8")
                self.status_text.configure(text=" 服務已停止", fg="#475569")
                self.hero_btn.configure(
                    text="▶  一鍵啟動 IMS 並開啟系統網頁",
                    bg="#1d4ed8",
                    activebackground="#1e40af",
                )
            self._render_site_buttons()

        def _detect_existing_service(self) -> None:
            pid = read_saved_pid()
            if pid and is_pid_alive(pid):
                saved_url = URL_FILE.read_text(encoding="ascii").strip() if URL_FILE.is_file() else self.current_url
                if check_health_live(saved_url):
                    self.current_pid = pid
                    self.current_url = saved_url
                    try:
                        self.current_port = int(saved_url.rsplit(":", 1)[1])
                        self.port_var.set(str(self.current_port))
                    except Exception:  # noqa: BLE001
                        pass
                    self._update_status_ui(True)
                    self._log(f"偵測到已在運行之 IMS 服務 (PID={pid})：{saved_url}")
                    return
            self._update_status_ui(False)

        def _schedule_status_poll(self) -> None:
            if self.running and not self.busy:
                alive = is_pid_alive(self.current_pid) and check_health_live(self.current_url, timeout=0.8)
                if not alive:
                    self.current_pid = None
                    self._update_status_ui(False)
                    self._log("偵測到 IMS 背景服務已停止。")
            self.root.after(4000, self._schedule_status_poll)

        def _on_hero_click(self) -> None:
            if self.running:
                self._open_ims_browser()
            else:
                self._start_service_async()

        def _start_service_async(self) -> None:
            if self.busy:
                return
            if not PYTHON_EXE.is_file():
                messagebox.showerror("找不到後端環境", f"找不到 {PYTHON_EXE}")
                return
            try:
                preferred = int(self.port_var.get().strip())
            except ValueError:
                preferred = 8010

            self.busy = True
            self.hero_btn.configure(state="disabled", text="⏳  正在啟動 IMS 服務...")
            self._log("正在尋找可用本機連接埠並啟動 IMS（MOCK 安全唯讀模式）...")

            def _worker() -> None:
                try:
                    DATA_DIR.mkdir(parents=True, exist_ok=True)
                    LOG_DIR.mkdir(parents=True, exist_ok=True)
                    port = find_free_port(preferred=preferred, max_scan=25)
                    url = f"http://127.0.0.1:{port}"
                    env = os.environ.copy()
                    env["IMS_ENV"] = "mock"
                    env["IMS_BIND_HOST"] = "127.0.0.1"
                    env["IMS_BIND_PORT"] = str(port)

                    out_f = (LOG_DIR / "ims-launcher.out.log").open("ab")
                    err_f = (LOG_DIR / "ims-launcher.err.log").open("ab")
                    proc = subprocess.Popen(
                        [str(PYTHON_EXE), "-m", "uvicorn", "ims.main:app", "--host", "127.0.0.1", "--port", str(port)],
                        cwd=str(REPO_ROOT),
                        env=env,
                        stdout=out_f,
                        stderr=err_f,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                    PID_FILE.write_text(str(proc.pid), encoding="ascii")
                    URL_FILE.write_text(url, encoding="ascii")

                    ready = False
                    for _ in range(30):
                        time.sleep(0.4)
                        if proc.poll() is not None:
                            break
                        if check_health_live(url):
                            ready = True
                            break

                    def _finish() -> None:
                        self.busy = False
                        self.hero_btn.configure(state="normal")
                        if ready:
                            self.current_pid = proc.pid
                            self.current_port = port
                            self.current_url = url
                            self.port_var.set(str(port))
                            self._update_status_ui(True)
                            self._log(f"IMS 啟動成功 (PID={proc.pid})：{url}")
                            self._open_ims_browser()
                        else:
                            PID_FILE.unlink(missing_ok=True)
                            URL_FILE.unlink(missing_ok=True)
                            self._update_status_ui(False)
                            self._log("啟動失敗，請查看 logs/ims-launcher.err.log")
                            messagebox.showerror("啟動失敗", "IMS 啟動未於預期時間內回應，請查看 logs/ims-launcher.err.log")

                    self.root.after(0, _finish)
                except Exception as exc:  # noqa: BLE001
                    msg = str(exc)

                    def _err() -> None:
                        self.busy = False
                        self.hero_btn.configure(state="normal")
                        self._update_status_ui(False)
                        self._log(f"啟動錯誤：{msg}")
                        messagebox.showerror("啟動錯誤", msg)

                    self.root.after(0, _err)

            threading.Thread(target=_worker, daemon=True).start()

        def _stop_service(self) -> None:
            pid = self.current_pid or read_saved_pid()
            if not pid or not is_pid_alive(pid):
                PID_FILE.unlink(missing_ok=True)
                URL_FILE.unlink(missing_ok=True)
                self.current_pid = None
                self._update_status_ui(False)
                self._log("目前沒有執行中的 IMS 服務。")
                return
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(pid), "/F", "/T"],
                        capture_output=True,
                        timeout=5,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                else:
                    os.kill(pid, 15)
            finally:
                PID_FILE.unlink(missing_ok=True)
                URL_FILE.unlink(missing_ok=True)
                self.current_pid = None
                self._update_status_ui(False)
                self._log(f"已安全停止 IMS 服務 (PID={pid})。")

        def _open_ims_browser(self) -> None:
            if not self.running:
                self._start_service_async()
                return
            webbrowser.open(self.current_url)
            self._log(f"已開啟瀏覽器：{self.current_url}")

        def _open_site(self, site: SiteEntry) -> None:
            if site.is_ims:
                self._open_ims_browser()
                return
            webbrowser.open(site.url)
            self._log(f"已切換開啟「{site.name}」：{site.url}")

        def _copy_url(self) -> None:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.current_url)
            self._log(f"已複製本機網址：{self.current_url}")

        def _run_backup_async(self) -> None:
            self._log("正在執行 SQLite WAL 安全熱備份與 SHA-256 完整性驗證...")

            def _worker() -> None:
                try:
                    summary = execute_hot_backup()
                    self.root.after(0, lambda: self._log(f"安全熱備份完成（不含機密）：{summary}"))
                except Exception as exc:  # noqa: BLE001
                    err = str(exc)
                    self.root.after(0, lambda: self._log(f"備份失敗：{err}"))

            threading.Thread(target=_worker, daemon=True).start()

        def _open_user_guide(self) -> None:
            if USER_GUIDE_PATH.is_file():
                os.startfile(str(USER_GUIDE_PATH))  # type: ignore[attr-defined]
                self._log(f"已開啟操作手冊：{USER_GUIDE_PATH.name}")
            else:
                messagebox.showinfo("提示", f"找不到操作手冊：{USER_GUIDE_PATH}")

        def _open_backup_dir(self) -> None:
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(str(BACKUP_DIR))  # type: ignore[attr-defined]
            self._log(f"已開啟備份資料夾：{BACKUP_DIR}")

        def _create_desktop_shortcut(self) -> None:
            if os.name != "nt":
                return
            target = str(CONTROL_HUB_BAT)
            workdir = str(REPO_ROOT)
            ps_script = (
                "$ws = New-Object -ComObject WScript.Shell; "
                "$desktop = [Environment]::GetFolderPath('Desktop'); "
                "$sc = $ws.CreateShortcut((Join-Path $desktop 'IMS Control Hub.lnk')); "
                f"$sc.TargetPath = '{target}'; "
                f"$sc.WorkingDirectory = '{workdir}'; "
                "$sc.Description = 'IMS 個人投資監控中樞 控制面板'; "
                "$sc.Save();"
            )
            try:
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command", ps_script],
                    check=True,
                    capture_output=True,
                    timeout=10,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                self._log("已於桌面建立「IMS Control Hub」捷徑。")
                messagebox.showinfo("完成", "已於桌面建立「IMS Control Hub」捷徑！")
            except Exception as exc:  # noqa: BLE001
                self._log(f"建立桌面捷徑失敗：{exc}")
                messagebox.showerror("錯誤", f"建立桌面捷徑失敗：{exc}")

        def _prompt_add_site(self) -> None:
            name = simpledialog.askstring("新增切換網站", "請輸入網站名稱（例如：其他本地系統 / 券商網站）：", parent=self.root)
            if not name:
                return
            url = simpledialog.askstring("新增切換網站", "請輸入完整網址（需以 http:// 或 https:// 開頭）：", parent=self.root)
            if not url:
                return
            try:
                self.sites = self.registry.add_site(name, url)
                self._render_site_buttons()
                self._log(f"已新增快速切換網站：{name} ({url})")
            except ValueError as exc:
                messagebox.showwarning("格式錯誤", str(exc))

        def _remove_site(self, idx: int) -> None:
            if 0 <= idx < len(self.sites):
                removed = self.sites[idx].name
                self.sites = self.registry.remove_site(idx)
                self._render_site_buttons()
                self._log(f"已移除快速切換網站：{removed}")

    root = tk.Tk()
    ImsControlHubApp(root)
    root.mainloop()


if __name__ == "__main__":
    launch_gui()
