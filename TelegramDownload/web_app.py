"""Telegram 影片下載器 Web 管理介面後端 (FastAPI)。"""

from __future__ import annotations

import asyncio
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime
import json
import mimetypes
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
import uuid

from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from telethon import TelegramClient
from telethon.errors import (
    ChatForwardsRestrictedError,
    FileReferenceExpiredError,
    FloodWaitError,
    InviteRequestSentError,
    SessionPasswordNeededError,
    UserAlreadyParticipantError,
)
from telethon.tl.functions.channels import JoinChannelRequest as TlJoinChannelRequest
from telethon.tl.functions.messages import ImportChatInviteRequest
from telethon.tl.types import (
    DocumentAttributeVideo,
    InputMessagesFilterDocument,
    InputMessagesFilterVideo,
)
import uvicorn
import zhconv

from downloader import (
    SESSION_NAME,
    STATE_FILENAME,
    get_video_filename,
    is_video_message,
    load_downloaded_ids,
    sanitize_name,
    save_downloaded_ids,
)
from fast_download import parallel_download_media
from video_index import VideoIndexDB, extract_hashtags

BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR))
ENV_PATH = BASE_DIR / ".env"
FAVORITES_PATH = BASE_DIR / ".favorites.json"
INDEX_DB_PATH = BASE_DIR / "video_index.db"
STATIC_DIR = BUNDLE_DIR / "static"


class ConfigPayload(BaseModel):
    api_id: str
    api_hash: str
    download_dir: str = "downloads"
    download_delay: float = 1.5
    classify_mode: str = "channel"  # "channel" | "channel_month" | "hashtag" | "rule"


class PhonePayload(BaseModel):
    phone: str


class VerifyPayload(BaseModel):
    code: str = ""
    password: str = ""


class DownloadRequest(BaseModel):
    channel_id: int
    limit: int | None = None
    force: bool = False


class SearchVideosRequest(BaseModel):
    channel_id: int | None = None
    scope: str = "all"  # "all" | "favorites" | "channel"
    source: str = "index"  # "index" | "telegram"
    query: str = ""
    limit: int = 80
    include_docs: bool = True
    min_duration: int | None = None
    max_duration: int | None = None
    min_size_mb: float | None = None
    hashtag: str = ""
    only_undownloaded: bool = False
    sort_by: str = "date_desc"
    filter_ads: bool = True


class AdSettingsPayload(BaseModel):
    enabled: bool = True
    filter_url_buttons: bool = True
    min_duration: int = 0


class ExcludeKeywordPayload(BaseModel):
    keyword: str


class IndexSyncRequest(BaseModel):
    scope: str = "all"  # "all" | "favorites" | "channel"
    channel_id: int | None = None
    max_per_channel: int = 300
    include_docs: bool = True


class RulePayload(BaseModel):
    keyword: str
    category: str


class RenameFilePayload(BaseModel):
    folder: str
    filename: str
    new_name: str


class MoveFilePayload(BaseModel):
    folder: str
    filename: str
    target_folder: str


class FavoritePayload(BaseModel):
    channel_id: int


class QueueRemovePayload(BaseModel):
    task_id: str


class SyncFavoritesRequest(BaseModel):
    limit_per_channel: int = 10
    force: bool = False


class SelectedVideoItem(BaseModel):
    channel_id: int
    message_id: int


class SelectedDownloadRequest(BaseModel):
    items: list[SelectedVideoItem]
    force: bool = False


class JoinTargetRequest(BaseModel):
    target: str


class LinkDownloadRequest(BaseModel):
    url: str
    force: bool = False


class WatchlistRulePayload(BaseModel):
    keyword: str
    min_duration: int = 0


class WatchlistDismissPayload(BaseModel):
    channel_id: int
    message_id: int


class FileRef(BaseModel):
    folder: str
    filename: str


class BatchDeletePayload(BaseModel):
    files: list[FileRef]


class BatchMovePayload(BaseModel):
    files: list[FileRef]
    target_folder: str


class FolderPayload(BaseModel):
    folder: str


class DeleteFilePayload(BaseModel):
    folder: str
    filename: str


def read_env_config() -> dict[str, Any]:
    """讀取 .env 設定而不中斷程式。"""
    values = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    api_id = str(values.get("TG_API_ID") or "").strip()
    api_hash = str(values.get("TG_API_HASH") or "").strip()
    download_dir = str(values.get("DOWNLOAD_DIR") or "downloads").strip() or "downloads"
    raw_delay = str(values.get("DOWNLOAD_DELAY") or "1.5").strip()
    classify_mode = str(values.get("CLASSIFY_MODE") or "channel").strip() or "channel"
    if classify_mode not in {"channel", "channel_month", "hashtag", "rule"}:
        classify_mode = "channel"
    try:
        delay = max(0.0, float(raw_delay))
    except ValueError:
        delay = 1.5

    configured = (
        bool(api_id)
        and bool(api_hash)
        and api_id.isdigit()
        and api_id != "12345678"
        and api_hash != "your_api_hash_here"
    )
    return {
        "configured": configured,
        "api_id": api_id,
        "api_hash": api_hash,
        "download_dir": download_dir,
        "download_delay": delay,
        "classify_mode": classify_mode,
    }


def resolve_download_root(download_dir: str) -> Path:
    """解析下載根目錄為絕對路徑。"""
    path = Path(download_dir)
    return path if path.is_absolute() else (BASE_DIR / path).resolve()


def build_query_variants(query: str) -> list[str]:
    """產生原始、簡體與繁體關鍵字變體以提升中文搜尋命中率。"""
    clean = query.strip()
    if not clean:
        return [""]
    variants: list[str] = []
    for candidate in (clean, zhconv.convert(clean, "zh-cn"), zhconv.convert(clean, "zh-tw")):
        if candidate and candidate not in variants:
            variants.append(candidate)
    return variants


def load_favorites() -> set[int]:
    """讀取常用頻道 ID 清單。"""
    if not FAVORITES_PATH.exists():
        return set()
    try:
        data = json.loads(FAVORITES_PATH.read_text(encoding="utf-8"))
        return {int(x) for x in data}
    except (OSError, ValueError, TypeError):
        return set()


def save_favorites(fav_ids: set[int]) -> None:
    """儲存常用頻道 ID 清單。"""
    FAVORITES_PATH.write_text(
        json.dumps(sorted(fav_ids), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def resolve_dest_dir(
    download_root: Path,
    channel_name: str,
    message: Any,
    rules: list[dict[str, Any]],
    classify_mode: str,
) -> Path:
    """依分類模式決定影片實際儲存子資料夾。"""
    base_channel = download_root / sanitize_name(channel_name)
    if classify_mode == "channel_month":
        month_dir = message.date.strftime("%Y-%m") if getattr(message, "date", None) else "unknown"
        return base_channel / month_dir
    if classify_mode == "hashtag":
        tags = extract_hashtags(getattr(message, "text", "") or "")
        tag_dir = sanitize_name(tags[0]) if tags else "未分類"
        return base_channel / tag_dir
    if classify_mode == "rule":
        text = f"{getattr(message, 'text', '') or ''} {get_video_filename(message)}".lower()
        text_sc = zhconv.convert(text, "zh-cn")
        for rule in rules:
            kw = str(rule["keyword"]).lower()
            kw_sc = zhconv.convert(kw, "zh-cn")
            if kw in text or kw_sc in text_sc:
                return download_root / sanitize_name(str(rule["category"]))
        return base_channel
    return base_channel


def get_chat_display_name(chat: Any) -> str:
    """取得頻道、群組、Saved Messages 或私人對話的顯示名稱。"""
    if getattr(chat, "title", None):
        return str(chat.title)
    if getattr(chat, "is_self", False):
        return "已儲存的訊息 (Saved Messages)"
    first = getattr(chat, "first_name", None) or ""
    last = getattr(chat, "last_name", None) or ""
    full = f"{first} {last}".strip()
    if full:
        return full
    username = getattr(chat, "username", None)
    if username:
        return f"@{username}"
    return str(getattr(chat, "id", "unknown"))


def safe_child_path(root: Path, *parts: str) -> Path:
    """確保目標路徑位於 root 目錄內，防止路徑穿越。"""
    candidate = (root.joinpath(*parts)).resolve()
    root_resolved = root.resolve()
    if candidate != root_resolved and root_resolved not in candidate.parents:
        raise HTTPException(status_code=400, detail="無效的路徑")
    return candidate


class TelegramManager:
    """統一管理單一 Telethon Client、登入流程與背景下載任務。"""

    def __init__(self) -> None:
        self.client: TelegramClient | None = None
        self.lock = asyncio.Lock()
        self.pending_phone: str | None = None
        self.pending_hash: str | None = None
        self.cached_authorized: bool | None = None
        self.cached_user: dict[str, Any] | None = None
        self.download_task: asyncio.Task[None] | None = None
        self.index_task: asyncio.Task[None] | None = None
        self.watchlist_task: asyncio.Task[None] | None = None
        self.notify_callback: Any = None
        self.index_db = VideoIndexDB(INDEX_DB_PATH)
        self.queue: list[dict[str, Any]] = []
        self.logs: deque[str] = deque(maxlen=150)
        self.job: dict[str, Any] = self._empty_job()
        self.index_job: dict[str, Any] = {
            "running": False,
            "current_channel": "",
            "done_channels": 0,
            "total_channels": 0,
            "indexed_videos": 0,
            "error": None,
        }

    def _empty_job(self) -> dict[str, Any]:
        return {
            "running": False,
            "channel_id": None,
            "channel_name": "",
            "phase": "idle",
            "total_videos": 0,
            "completed_videos": 0,
            "skipped_videos": 0,
            "current_file": "",
            "current_bytes": 0,
            "total_bytes": 0,
            "speed_bps": 0,
            "eta_seconds": 0,
            "error": None,
        }

    def add_log(self, text: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.logs.append(f"[{stamp}] {text}")

    async def ensure_client(self) -> TelegramClient:
        """取得並連線共用的 TelegramClient。"""
        cfg = read_env_config()
        if not cfg["configured"]:
            raise HTTPException(status_code=400, detail="尚未設定有效的 TG_API_ID 與 TG_API_HASH")

        async with self.lock:
            if self.client is None:
                session_path = str(BASE_DIR / SESSION_NAME)
                self.client = TelegramClient(session_path, int(cfg["api_id"]), cfg["api_hash"])
            if not self.client.is_connected():
                await self.client.connect()
            return self.client

    async def disconnect(self) -> None:
        """關閉背景任務與 TelegramClient 連線。"""
        if self.download_task and not self.download_task.done():
            self.download_task.cancel()
            try:
                await self.download_task
            except asyncio.CancelledError:
                pass
        if self.client and self.client.is_connected():
            await self.client.disconnect()
        self.client = None
        self.cached_authorized = None
        self.cached_user = None

    async def get_status(self) -> dict[str, Any]:
        """回傳設定、登入狀態與目前下載任務狀態。"""
        cfg = read_env_config()
        authorized = False
        user_info = None

        if cfg["configured"]:
            if self.cached_authorized is True and self.cached_user is not None:
                authorized = True
                user_info = self.cached_user
            else:
                try:
                    client = await self.ensure_client()
                    authorized = await client.is_user_authorized()
                    self.cached_authorized = authorized
                    if authorized:
                        me = await client.get_me()
                        user_info = {
                            "id": me.id,
                            "name": f"{me.first_name or ''} {me.last_name or ''}".strip() or "Telegram 使用者",
                            "username": me.username or "",
                            "phone": me.phone or "",
                        }
                        self.cached_user = user_info
                except Exception as exc:
                    self.add_log(f"連線檢查異常：{exc}")

        return {
            "config": {
                "configured": cfg["configured"],
                "api_id": cfg["api_id"],
                "api_hash_masked": (cfg["api_hash"][:4] + "****" + cfg["api_hash"][-4:])
                if len(cfg["api_hash"]) >= 8
                else ("已設定" if cfg["api_hash"] else ""),
                "download_dir": cfg["download_dir"],
                "download_delay": cfg["download_delay"],
                "classify_mode": cfg["classify_mode"],
            },
            "auth": {
                "authorized": authorized,
                "user": user_info,
                "pending_phone": self.pending_phone,
            },
            "job": {**self.job, "logs": list(self.logs)},
            "index_job": self.index_job,
            "queue": [
                {"id": item["id"], "type": item["type"], "label": item["label"]}
                for item in self.queue
            ],
        }

    async def save_config(self, payload: ConfigPayload) -> None:
        """儲存 .env 設定並重置 Client 以套用新憑證。"""
        api_id = payload.api_id.strip()
        api_hash = payload.api_hash.strip()
        if not api_id.isdigit():
            raise HTTPException(status_code=400, detail="TG_API_ID 必須為純數字")
        if len(api_hash) < 10:
            raise HTTPException(status_code=400, detail="TG_API_HASH 格式不正確")

        classify_mode = payload.classify_mode.strip() or "channel"
        if classify_mode not in {"channel", "channel_month", "hashtag", "rule"}:
            classify_mode = "channel"

        content = (
            f"TG_API_ID={api_id}\n"
            f"TG_API_HASH={api_hash}\n"
            f"DOWNLOAD_DIR={payload.download_dir.strip() or 'downloads'}\n"
            f"DOWNLOAD_DELAY={max(0.0, payload.download_delay)}\n"
            f"CLASSIFY_MODE={classify_mode}\n"
        )
        ENV_PATH.write_text(content, encoding="utf-8")
        await self.disconnect()
        self.add_log("已更新 .env 設定。")

    async def send_code(self, phone: str) -> dict[str, str]:
        """發送 Telegram 登入驗證碼。"""
        client = await self.ensure_client()
        if await client.is_user_authorized():
            return {"status": "already_authorized"}

        clean_phone = phone.strip()
        if not clean_phone:
            raise HTTPException(status_code=400, detail="請輸入手機號碼（含國碼，例如 +886912345678）")

        sent = await client.send_code_request(clean_phone)
        self.pending_phone = clean_phone
        self.pending_hash = sent.phone_code_hash
        self.add_log(f"已發送驗證碼至 {clean_phone}")
        return {"status": "code_sent"}

    async def verify_code(self, code: str, password: str) -> dict[str, str]:
        """驗證登入碼或兩步驟驗證密碼。"""
        client = await self.ensure_client()
        if await client.is_user_authorized():
            return {"status": "authorized"}

        try:
            if password and not code:
                await client.sign_in(password=password)
            else:
                if not self.pending_phone or not self.pending_hash:
                    raise HTTPException(status_code=400, detail="請先發送驗證碼")
                await client.sign_in(
                    phone=self.pending_phone,
                    code=code.strip(),
                    phone_code_hash=self.pending_hash,
                )
        except SessionPasswordNeededError:
            self.add_log("此帳號已開啟兩步驟驗證，請輸入密碼。")
            return {"status": "password_required"}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"登入失敗：{exc}") from exc

        self.pending_phone = None
        self.pending_hash = None
        self.cached_authorized = None
        self.cached_user = None
        self.add_log("Telegram 登入成功！")
        return {"status": "authorized"}

    async def list_dialogs(self) -> list[dict[str, Any]]:
        """列出已加入的頻道與群組。"""
        client = await self.ensure_client()
        if not await client.is_user_authorized():
            raise HTTPException(status_code=401, detail="請先登入 Telegram 帳號")

        cfg = read_env_config()
        download_root = resolve_download_root(cfg["download_dir"])
        favorites = load_favorites()

        dialogs: list[dict[str, Any]] = []
        seen_ids: set[int] = set()
        async for dialog in client.iter_dialogs():
            if not (dialog.is_channel or dialog.is_group or dialog.is_user):
                continue
            if dialog.id in seen_ids:
                continue
            seen_ids.add(dialog.id)

            name = get_chat_display_name(dialog.entity) if dialog.is_user else (dialog.name or "(無名稱)")
            if dialog.is_user:
                if getattr(dialog.entity, "is_self", False):
                    kind = "Saved Messages"
                elif getattr(dialog.entity, "bot", False):
                    kind = "機器人"
                else:
                    kind = "私人對話"
            elif dialog.is_channel and not dialog.is_group:
                kind = "頻道"
            else:
                kind = "群組"
            noforwards = bool(getattr(dialog.entity, "noforwards", False))
            folder = download_root / sanitize_name(name or str(dialog.id))
            downloaded_count = len(load_downloaded_ids(folder / STATE_FILENAME))

            dialogs.append(
                {
                    "id": dialog.id,
                    "name": name,
                    "kind": kind,
                    "noforwards": noforwards,
                    "favorite": dialog.id in favorites,
                    "downloaded_count": downloaded_count,
                }
            )
        dialogs.sort(key=lambda d: (not d["favorite"], d["name"].lower()))
        return dialogs

    def toggle_favorite(self, channel_id: int) -> bool:
        """切換頻道的常用釘選狀態。"""
        favorites = load_favorites()
        if channel_id in favorites:
            favorites.remove(channel_id)
            is_fav = False
        else:
            favorites.add(channel_id)
            is_fav = True
        save_favorites(favorites)
        return is_fav

    async def join_by_target(self, target: str) -> dict[str, Any]:
        """透過 @username、公開連結或私人邀請連結加入頻道/群組。"""
        client = await self.ensure_client()
        if not await client.is_user_authorized():
            raise HTTPException(status_code=401, detail="請先登入 Telegram 帳號")

        raw = target.strip()
        if not raw:
            raise HTTPException(status_code=400, detail="請輸入 @username 或邀請連結")

        invite_match = re.search(r"(?:t\.me|telegram\.me)/(?:\+|joinchat/)([A-Za-z0-9_-]+)", raw)
        try:
            if invite_match:
                invite_hash = invite_match.group(1)
                await client(ImportChatInviteRequest(invite_hash))
                self.add_log(f"已透過邀請連結加入頻道/群組。")
                return {"ok": True, "message": "已成功加入頻道 / 群組！"}

            username = raw
            pub_match = re.search(r"(?:t\.me|telegram\.me)/([A-Za-z0-9_]{3,})(?:/\d+)?", raw)
            if pub_match:
                username = pub_match.group(1)
            username = username.lstrip("@")
            entity = await client.get_entity(username)
            await client(TlJoinChannelRequest(entity))
            title = getattr(entity, "title", None) or username
            self.add_log(f"已加入「{title}」。")
            return {"ok": True, "message": f"已成功加入「{title}」！"}
        except UserAlreadyParticipantError:
            return {"ok": True, "message": "你已經在這個頻道 / 群組中了。"}
        except InviteRequestSentError:
            return {"ok": True, "message": "已送出加入申請，需等待管理員審核通過。"}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"加入失敗：{exc}") from exc

    async def download_by_link(self, url: str, force: bool = False) -> dict[str, Any]:
        """解析 Telegram 影片訊息連結 (t.me/...) 並加入下載佇列。"""
        client = await self.ensure_client()
        if not await client.is_user_authorized():
            raise HTTPException(status_code=401, detail="請先登入 Telegram 帳號")

        raw = url.strip()
        priv_match = re.search(r"(?:t\.me|telegram\.me)/c/(\d+)/(\d+)", raw)
        pub_match = re.search(r"(?:t\.me|telegram\.me)/([A-Za-z0-9_]{3,})/(\d+)", raw)

        if priv_match:
            target_entity_ref: Any = int(f"-100{priv_match.group(1)}")
            msg_id = int(priv_match.group(2))
        elif pub_match:
            target_entity_ref = pub_match.group(1)
            msg_id = int(pub_match.group(2))
        else:
            raise HTTPException(
                status_code=400,
                detail="無法辨識影片訊息連結，格式應為 t.me/頻道名稱/訊息ID 或 t.me/c/頻道ID/訊息ID",
            )

        try:
            entity = await client.get_entity(target_entity_ref)
            msg = await client.get_messages(entity, ids=msg_id)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"讀取連結失敗（請確認已加入該私人頻道或連結正確）：{exc}") from exc

        if not msg or not is_video_message(msg):
            raise HTTPException(status_code=404, detail="該連結訊息不包含可下載的影片")
        if getattr(entity, "noforwards", False) or getattr(msg, "noforwards", False):
            raise HTTPException(status_code=403, detail="該頻道或訊息已開啟「禁止儲存內容」，無法下載")

        channel_id = getattr(entity, "id", None)
        if getattr(entity, "broadcast", False) or getattr(entity, "megagroup", False):
            channel_id = int(f"-100{entity.id}") if not str(entity.id).startswith("-100") else entity.id

        req = SelectedDownloadRequest(
            items=[SelectedVideoItem(channel_id=int(channel_id), message_id=msg.id)],
            force=force,
        )
        title = getattr(entity, "title", None) or get_video_filename(msg)
        return await self._enqueue("selected", f"連結下載：{title} #{msg.id}", req)

    def _serialize_video_message(
        self,
        message: Any,
        chat: Any,
        download_root: Path,
        downloaded_cache: dict[str, set[int]],
    ) -> dict[str, Any] | None:
        if not is_video_message(message):
            return None
        if getattr(chat, "noforwards", False) or getattr(message, "noforwards", False):
            return None

        chat_title = get_chat_display_name(chat) if chat else ""
        chat_id = message.chat_id or getattr(chat, "id", None)
        if not chat_title or chat_id is None:
            return None

        folder_name = sanitize_name(chat_title)
        if folder_name not in downloaded_cache:
            downloaded_cache[folder_name] = load_downloaded_ids(
                download_root / folder_name / STATE_FILENAME
            )

        doc = message.video or message.document
        duration = 0
        width = 0
        height = 0
        if doc and getattr(doc, "attributes", None):
            for attr in doc.attributes:
                if isinstance(attr, DocumentAttributeVideo):
                    duration = int(getattr(attr, "duration", 0) or 0)
                    width = int(getattr(attr, "w", 0) or 0)
                    height = int(getattr(attr, "h", 0) or 0)
                    break

        full_caption = (message.text or "").strip()
        first_line = full_caption.splitlines()[0].strip() if full_caption else ""
        display_title = first_line[:90] + ("..." if len(first_line) > 90 else "")
        short_caption = full_caption.replace("\n", " ").strip()
        if len(short_caption) > 140:
            short_caption = short_caption[:137] + "..."
        filename = get_video_filename(message)
        tags = extract_hashtags(full_caption)
        has_url_button = False
        markup = getattr(message, "reply_markup", None)
        if markup and getattr(markup, "rows", None):
            for row in markup.rows:
                for btn in getattr(row, "buttons", []):
                    if getattr(btn, "url", None):
                        has_url_button = True
                        break
                if has_url_button:
                    break

        return {
            "channel_id": chat_id,
            "channel_name": chat_title,
            "message_id": message.id,
            "date": message.date.strftime("%Y-%m-%d %H:%M") if message.date else "",
            "date_ts": message.date.timestamp() if message.date else 0,
            "title": display_title or filename,
            "caption": short_caption,
            "full_caption": full_caption,
            "filename": filename,
            "file_unique_id": str(getattr(doc, "id", "") or ""),
            "size": getattr(doc, "size", 0) or 0,
            "duration": duration,
            "width": width,
            "height": height,
            "hashtags": tags,
            "has_url_button": has_url_button,
            "is_duplicate": False,
            "noforwards": False,
            "downloaded": message.id in downloaded_cache[folder_name],
        }

    async def _collect_entity_videos(
        self,
        client: TelegramClient,
        entity: Any,
        query: str,
        limit: int,
        include_docs: bool,
        download_root: Path,
        downloaded_cache: dict[str, set[int]],
    ) -> list[dict[str, Any]]:
        if entity is not None and getattr(entity, "noforwards", False):
            return []

        filters = [InputMessagesFilterVideo]
        if include_docs:
            filters.append(InputMessagesFilterDocument)

        variants = build_query_variants(query)
        seen_keys: set[tuple[int, int]] = set()
        items: list[dict[str, Any]] = []

        for q_variant in variants:
            for msg_filter in filters:
                async for message in client.iter_messages(
                    entity,
                    limit=limit,
                    search=q_variant or None,
                    filter=msg_filter,
                ):
                    chat = message.chat or entity
                    item = self._serialize_video_message(message, chat, download_root, downloaded_cache)
                    if not item:
                        continue
                    key = (item["channel_id"], item["message_id"])
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    items.append(item)

        # 若指定頻道搜尋時伺服器端分詞未命中，改抓近期影片做本地繁簡子字串比對
        if entity is not None and query and not items:
            lower_variants = [v.lower() for v in variants]
            scan_limit = min(max(limit * 4, 100), 300)
            for msg_filter in filters:
                async for message in client.iter_messages(
                    entity,
                    limit=scan_limit,
                    filter=msg_filter,
                ):
                    chat = message.chat or entity
                    item = self._serialize_video_message(message, chat, download_root, downloaded_cache)
                    if not item:
                        continue
                    haystack = f"{item['full_caption']} {item['filename']}".lower()
                    if not any(v in haystack for v in lower_variants):
                        continue
                    key = (item["channel_id"], item["message_id"])
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    items.append(item)
                    if len(items) >= limit:
                        break
        return items

    async def start_index_sync(self, req: IndexSyncRequest) -> None:
        """啟動背景建立/更新本機影片索引任務。"""
        if self.index_task and not self.index_task.done():
            raise HTTPException(status_code=409, detail="索引更新正在執行中")
        client = await self.ensure_client()
        if not await client.is_user_authorized():
            raise HTTPException(status_code=401, detail="請先登入 Telegram 帳號")

        self.index_job = {
            "running": True,
            "current_channel": "",
            "done_channels": 0,
            "total_channels": 0,
            "indexed_videos": 0,
            "error": None,
        }
        self.index_task = asyncio.create_task(self._index_sync_worker(req))

    async def _index_sync_worker(self, req: IndexSyncRequest) -> None:
        cfg = read_env_config()
        download_root = resolve_download_root(cfg["download_dir"])
        downloaded_cache: dict[str, set[int]] = {}
        max_per = max(20, min(req.max_per_channel, 2000))

        try:
            client = await self.ensure_client()
            targets: list[tuple[int, str, Any]] = []

            if req.scope == "channel" and req.channel_id is not None:
                ent = await client.get_entity(req.channel_id)
                if not getattr(ent, "noforwards", False):
                    targets.append((req.channel_id, getattr(ent, "title", None) or str(req.channel_id), ent))
            else:
                favs = load_favorites() if req.scope == "favorites" else set()
                seen: set[int] = set()
                async for dialog in client.iter_dialogs():
                    if not (dialog.is_channel or dialog.is_group or dialog.is_user):
                        continue
                    if dialog.id in seen or getattr(dialog.entity, "noforwards", False):
                        continue
                    if req.scope == "favorites" and dialog.id not in favs:
                        continue
                    seen.add(dialog.id)
                    dname = get_chat_display_name(dialog.entity) if dialog.is_user else (dialog.name or str(dialog.id))
                    targets.append((dialog.id, dname, dialog.entity))

            self.index_job["total_channels"] = len(targets)
            filters = [InputMessagesFilterVideo]
            if req.include_docs:
                filters.append(InputMessagesFilterDocument)

            for cid, cname, entity in targets:
                self.index_job["current_channel"] = cname
                last_id = self.index_db.get_last_msg_id(cid)
                rows_map: dict[int, dict[str, Any]] = {}
                max_seen_id = last_id

                for msg_filter in filters:
                    async for msg in client.iter_messages(
                        entity,
                        limit=max_per,
                        min_id=last_id,
                        filter=msg_filter,
                    ):
                        if msg.id > max_seen_id:
                            max_seen_id = msg.id
                        item = self._serialize_video_message(msg, entity, download_root, downloaded_cache)
                        if not item:
                            continue
                        full_cap = item["full_caption"]
                        rows_map[msg.id] = {
                            "channel_id": cid,
                            "message_id": msg.id,
                            "channel_name": cname,
                            "date_ts": item["date_ts"],
                            "date_str": item["date"],
                            "caption": full_cap,
                            "caption_sc": zhconv.convert(full_cap, "zh-cn"),
                            "filename": item["filename"],
                            "filename_sc": zhconv.convert(item["filename"], "zh-cn"),
                            "file_unique_id": item["file_unique_id"],
                            "size": item["size"],
                            "duration": item["duration"],
                            "width": item["width"],
                            "height": item["height"],
                            "hashtags": json.dumps(item["hashtags"], ensure_ascii=False),
                            "has_url_button": 1 if item["has_url_button"] else 0,
                        }

                added = self.index_db.upsert_channel_batch(cid, cname, list(rows_map.values()), max_seen_id)
                self.index_job["indexed_videos"] += added
                self.index_job["done_channels"] += 1

            self.add_log(
                f"索引同步完成：掃描 {len(targets)} 個頻道，新增/更新 {self.index_job['indexed_videos']} 支影片。"
            )
        except Exception as exc:
            self.index_job["error"] = str(exc)
            self.add_log(f"索引同步失敗：{exc}")
        finally:
            self.index_job["running"] = False

    def _is_message_ad(self, message: Any, ad_cfg: dict[str, Any]) -> bool:
        if not ad_cfg.get("enabled"):
            return False
        has_url_btn = False
        markup = getattr(message, "reply_markup", None)
        if markup and getattr(markup, "rows", None):
            for row in markup.rows:
                if any(getattr(btn, "url", None) for btn in getattr(row, "buttons", [])):
                    has_url_btn = True
                    break
        doc = message.video or message.document
        duration = 0
        if doc and getattr(doc, "attributes", None):
            for attr in doc.attributes:
                if isinstance(attr, DocumentAttributeVideo):
                    duration = int(getattr(attr, "duration", 0) or 0)
                    break
        return self.index_db.is_ad_content(
            caption=getattr(message, "text", "") or "",
            filename=get_video_filename(message),
            duration=duration,
            has_url_button=has_url_btn,
            ad_cfg=ad_cfg,
        )

    def _apply_local_filters(self, items: list[dict[str, Any]], req: SearchVideosRequest) -> list[dict[str, Any]]:
        filtered = []
        clean_tag = req.hashtag.strip().lstrip("#").lower()
        ad_cfg = self.index_db.get_ad_settings() if req.filter_ads else {"enabled": False}
        for it in items:
            if ad_cfg.get("enabled") and self.index_db.is_ad_content(
                caption=it.get("full_caption") or it.get("caption") or "",
                filename=it.get("filename") or "",
                duration=it.get("duration", 0),
                has_url_button=bool(it.get("has_url_button")),
                ad_cfg=ad_cfg,
            ):
                continue
            if req.only_undownloaded and it.get("downloaded"):
                continue
            if req.min_duration and it.get("duration", 0) < req.min_duration:
                continue
            if req.max_duration and it.get("duration", 0) > req.max_duration:
                continue
            if req.min_size_mb and it.get("size", 0) < req.min_size_mb * 1024 * 1024:
                continue
            if clean_tag:
                tags_lower = [t.lower() for t in it.get("hashtags", [])]
                if clean_tag not in tags_lower:
                    continue
            filtered.append(it)

        if req.sort_by == "size_desc":
            filtered.sort(key=lambda x: (x.get("size", 0), x.get("date_ts", 0)), reverse=True)
        elif req.sort_by == "duration_desc":
            filtered.sort(key=lambda x: (x.get("duration", 0), x.get("date_ts", 0)), reverse=True)
        else:
            filtered.sort(key=lambda x: x.get("date_ts", 0), reverse=True)
        return filtered[: max(1, min(req.limit, 200))]

    async def search_videos(self, req: SearchVideosRequest) -> list[dict[str, Any]]:
        """依關鍵字、屬性與範圍搜尋可下載的影片訊息（支援本機索引與即時搜尋）。"""
        cfg = read_env_config()
        download_root = resolve_download_root(cfg["download_dir"])

        if req.source == "index":
            dl_map: dict[str, set[int]] = {}
            if download_root.exists():
                for entry in download_root.iterdir():
                    if entry.is_dir():
                        dl_map[entry.name] = load_downloaded_ids(entry / STATE_FILENAME)
            return self.index_db.search(
                query=req.query,
                scope=req.scope,
                channel_id=req.channel_id,
                fav_ids=load_favorites(),
                min_duration=req.min_duration,
                max_duration=req.max_duration,
                min_size_mb=req.min_size_mb,
                hashtag=req.hashtag,
                only_undownloaded=req.only_undownloaded,
                downloaded_by_channel=dl_map,
                sanitize_fn=sanitize_name,
                sort_by=req.sort_by,
                limit=max(1, min(req.limit, 200)),
                filter_ads=req.filter_ads,
            )

        client = await self.ensure_client()
        if not await client.is_user_authorized():
            raise HTTPException(status_code=401, detail="請先登入 Telegram 帳號")

        query = req.query.strip()
        limit = max(1, min(req.limit, 200))
        downloaded_cache: dict[str, set[int]] = {}

        if req.scope == "favorites":
            fav_ids = load_favorites()
            if not fav_ids:
                raise HTTPException(status_code=400, detail="尚未釘選任何常用頻道，請先在頻道列表點擊星號釘選")
            per_limit = max(10, min(limit, 50))
            sem = asyncio.Semaphore(3)

            async def fetch_fav(cid: int) -> list[dict[str, Any]]:
                async with sem:
                    try:
                        entity = await client.get_entity(cid)
                        return await self._collect_entity_videos(
                            client, entity, query, per_limit, req.include_docs, download_root, downloaded_cache
                        )
                    except Exception:
                        return []

            batches = await asyncio.gather(*(fetch_fav(cid) for cid in fav_ids))
            all_items = [item for batch in batches for item in batch]
            return self._apply_local_filters(all_items, req)

        if req.channel_id is None and not query:
            raise HTTPException(status_code=400, detail="即時搜尋全部頻道時請輸入關鍵字，或先改用「本機索引秒搜」")

        target_entity = await client.get_entity(req.channel_id) if req.channel_id is not None else None
        items = await self._collect_entity_videos(
            client, target_entity, query, limit, req.include_docs, download_root, downloaded_cache
        )
        return self._apply_local_filters(items, req)

    async def _enqueue(self, job_type: str, label: str, payload: Any) -> dict[str, Any]:
        """將下載任務加入佇列，若目前無執行中任務則立即啟動。"""
        client = await self.ensure_client()
        if not await client.is_user_authorized():
            raise HTTPException(status_code=401, detail="請先登入 Telegram 帳號")

        item = {
            "id": uuid.uuid4().hex[:8],
            "type": job_type,
            "label": label,
            "payload": payload,
        }
        self.queue.append(item)
        if not self.download_task or self.download_task.done():
            self.download_task = asyncio.create_task(self._queue_runner())
            return {"queued": False, "position": 0}
        self.add_log(f"已加入下載佇列：{label}（目前排隊數：{len(self.queue)}）")
        return {"queued": True, "position": len(self.queue)}

    async def start_download(self, req: DownloadRequest) -> dict[str, Any]:
        """將頻道批次下載加入佇列。"""
        return await self._enqueue("channel", f"頻道 ID {req.channel_id}", req)

    async def start_selected_download(self, req: SelectedDownloadRequest) -> dict[str, Any]:
        """將勾選影片下載加入佇列。"""
        if not req.items:
            raise HTTPException(status_code=400, detail="請至少勾選一支影片")
        return await self._enqueue("selected", f"勾選影片 ({len(req.items)} 支)", req)

    async def sync_favorites(self, req: SyncFavoritesRequest) -> dict[str, Any]:
        """將同步全部常用頻道加入佇列。"""
        fav_ids = load_favorites()
        if not fav_ids:
            raise HTTPException(status_code=400, detail="尚未釘選任何常用頻道")
        return await self._enqueue(
            "sync_favorites",
            f"同步常用頻道 ({len(fav_ids)} 個)",
            req,
        )

    def remove_queue_item(self, task_id: str) -> bool:
        """從等待佇列移除指定任務。"""
        before = len(self.queue)
        self.queue = [item for item in self.queue if item["id"] != task_id]
        return len(self.queue) < before

    def clear_queue(self) -> int:
        """清空等待中的下載佇列。"""
        count = len(self.queue)
        self.queue.clear()
        return count

    async def stop_download(self) -> None:
        """中斷目前執行中的下載任務。"""
        if self.download_task and not self.download_task.done():
            self.download_task.cancel()
            self.add_log("正在停止下載任務...")

    async def _queue_runner(self) -> None:
        """依序消費下載佇列中的任務。"""
        while self.queue:
            item = self.queue.pop(0)
            self.job = self._empty_job()
            self.job["running"] = True
            self.job["channel_name"] = item["label"]
            self.job["phase"] = "scanning"

            try:
                if item["type"] == "channel":
                    await self._download_worker(item["payload"])
                elif item["type"] == "selected":
                    await self._selected_download_worker(item["payload"])
                elif item["type"] == "sync_favorites":
                    await self._sync_favorites_worker(item["payload"])
            except asyncio.CancelledError:
                self.job["phase"] = "stopped"
                self.job["running"] = False
                self.add_log("已手動停止目前任務。")
                break
            except Exception as exc:
                self.job["phase"] = "error"
                self.job["error"] = str(exc)
                self.add_log(f"任務發生錯誤：{exc}")
            finally:
                self.job["running"] = False

    async def _sync_favorites_worker(self, req: SyncFavoritesRequest) -> None:
        cfg = read_env_config()
        download_root = resolve_download_root(cfg["download_dir"])
        delay = cfg["download_delay"]
        classify_mode = cfg["classify_mode"]
        rules = self.index_db.list_rules()
        client = await self.ensure_client()
        fav_ids = load_favorites()
        limit = max(1, req.limit_per_channel)

        ad_cfg = self.index_db.get_ad_settings()
        skipped_ads = 0
        entries: list[tuple[Any, Path, Path]] = []
        for cid in fav_ids:
            try:
                entity = await client.get_entity(cid)
            except Exception:
                continue
            channel_name = getattr(entity, "title", None) or str(cid)
            if getattr(entity, "noforwards", False):
                self.add_log(f"「{channel_name}」禁止儲存，已略過。")
                continue
            state_dir = download_root / sanitize_name(channel_name)
            state_file = state_dir / STATE_FILENAME
            downloaded_ids = set() if req.force else load_downloaded_ids(state_file)
            count = 0
            channel_msgs = []
            async for msg in client.iter_messages(entity):
                if not is_video_message(msg) or getattr(msg, "noforwards", False):
                    continue
                if not req.force and msg.id in downloaded_ids:
                    break
                if self._is_message_ad(msg, ad_cfg):
                    skipped_ads += 1
                    continue
                channel_msgs.append(msg)
                count += 1
                if count >= limit:
                    break
            channel_msgs.reverse()
            for msg in channel_msgs:
                dest_dir = resolve_dest_dir(download_root, channel_name, msg, rules, classify_mode)
                entries.append((msg, state_dir, dest_dir))

        if skipped_ads:
            self.add_log(f"已自動略過 {skipped_ads} 支廣告/推廣影片。")

        if not entries:
            self.job["phase"] = "done"
            self.add_log("所有常用頻道皆已是最新，沒有新影片。")
            return

        self.add_log(f"常用頻道同步共找到 {len(entries)} 支新影片。")
        await self._download_message_list(client, entries, delay, req.force)

    async def _download_message_list(
        self,
        client: TelegramClient,
        entries: list[tuple[Any, Path, Path]],
        delay: float,
        force: bool,
    ) -> None:
        """共用下載迴圈，依序下載 (message, state_dir, dest_dir) 清單。"""
        part_path: Path | None = None
        state_cache: dict[Path, set[int]] = {}
        self.job["phase"] = "downloading"
        self.job["total_videos"] = len(entries)

        try:
            for index, (message, state_dir, dest_dir) in enumerate(entries, start=1):
                state_dir.mkdir(parents=True, exist_ok=True)
                dest_dir.mkdir(parents=True, exist_ok=True)
                state_file = state_dir / STATE_FILENAME
                if state_dir not in state_cache:
                    state_cache[state_dir] = set() if force else load_downloaded_ids(state_file)
                downloaded_ids = state_cache[state_dir]

                filename = get_video_filename(message)
                dest_path = dest_dir / filename
                self.job["current_file"] = filename

                if not force and dest_path.exists():
                    downloaded_ids.add(message.id)
                    save_downloaded_ids(state_file, downloaded_ids)
                    self.job["skipped_videos"] += 1
                    self.job["completed_videos"] += 1
                    self.add_log(f"[{index}/{len(entries)}] 檔案已存在，略過：{filename}")
                    continue

                part_path = dest_path.with_suffix(dest_path.suffix + ".part")
                meta_path = part_path.with_suffix(part_path.suffix + ".meta.json")
                if force:
                    part_path.unlink(missing_ok=True)
                    meta_path.unlink(missing_ok=True)

                doc = message.video or message.document
                self.job["current_bytes"] = 0
                self.job["total_bytes"] = getattr(doc, "size", 0) or 0
                self.job["speed_bps"] = 0
                self.job["eta_seconds"] = 0
                self.add_log(f"[{index}/{len(entries)}] 下載中：{filename}")

                speed_state = {"t": time.monotonic(), "b": 0, "refreshed": False}

                while True:
                    try:
                        def on_progress(received: int, total: int) -> None:
                            self.job["current_bytes"] = received
                            if total:
                                self.job["total_bytes"] = total
                            now = time.monotonic()
                            dt = now - speed_state["t"]
                            if dt >= 0.6:
                                delta_b = max(0, received - speed_state["b"])
                                bps = int(delta_b / dt)
                                self.job["speed_bps"] = bps
                                if bps > 0 and total > received:
                                    self.job["eta_seconds"] = int((total - received) / bps)
                                else:
                                    self.job["eta_seconds"] = 0
                                speed_state["t"] = now
                                speed_state["b"] = received

                        ok = await parallel_download_media(
                            client,
                            message,
                            part_path,
                            progress_callback=on_progress,
                            workers=3,
                        )
                        if ok and part_path.exists():
                            part_path.replace(dest_path)
                            meta_path.unlink(missing_ok=True)
                            downloaded_ids.add(message.id)
                            save_downloaded_ids(state_file, downloaded_ids)
                            self.job["completed_videos"] += 1
                            self.add_log(f"[{index}/{len(entries)}] 完成：{filename}")
                        else:
                            self.add_log(f"[{index}/{len(entries)}] 下載失敗：{filename}")
                        self.job["speed_bps"] = 0
                        self.job["eta_seconds"] = 0
                        part_path = None
                        break
                    except FileReferenceExpiredError:
                        if speed_state["refreshed"]:
                            self.add_log(f"[{index}/{len(entries)}] 檔案憑證已過期且刷新失敗，略過：{filename}")
                            break
                        speed_state["refreshed"] = True
                        self.add_log(f"[{index}/{len(entries)}] 檔案憑證過期，自動重新取得訊息...")
                        fresh = await client.get_messages(message.chat_id, ids=message.id)
                        if not fresh:
                            break
                        message = fresh
                    except FloodWaitError as exc:
                        wait_sec = exc.seconds + 1
                        self.add_log(f"觸發速率限制，暫停 {wait_sec} 秒後重試...")
                        await asyncio.sleep(wait_sec)

                if index < len(entries) and delay > 0:
                    await asyncio.sleep(delay)

            self.job["phase"] = "done"
            self.job["current_file"] = ""
            self.job["speed_bps"] = 0
            self.job["eta_seconds"] = 0
            self.add_log(
                f"任務結束：共處理 {self.job['completed_videos']} / {self.job['total_videos']} 支影片。"
            )
        except asyncio.CancelledError:
            self.job["phase"] = "stopped"
            self.job["speed_bps"] = 0
            self.job["eta_seconds"] = 0
            self.add_log("下載任務已手動停止（已保留斷點進度，下次可接續下載）。")
            raise
        except ChatForwardsRestrictedError:
            if part_path and part_path.exists():
                part_path.unlink(missing_ok=True)
                part_path.with_suffix(part_path.suffix + ".meta.json").unlink(missing_ok=True)
            self.job["phase"] = "error"
            self.job["error"] = "此頻道受內容保護限制，無法下載。"
            self.add_log("此頻道受內容保護限制，已停止下載。")

    async def _selected_download_worker(self, req: SelectedDownloadRequest) -> None:
        cfg = read_env_config()
        download_root = resolve_download_root(cfg["download_dir"])
        delay = cfg["download_delay"]
        classify_mode = cfg["classify_mode"]
        rules = self.index_db.list_rules()

        try:
            client = await self.ensure_client()
            grouped: dict[int, list[int]] = {}
            for item in req.items:
                grouped.setdefault(item.channel_id, []).append(item.message_id)

            entries: list[tuple[Any, Path, Path]] = []
            for channel_id, msg_ids in grouped.items():
                entity = await client.get_entity(channel_id)
                channel_name = get_chat_display_name(entity)
                if getattr(entity, "noforwards", False):
                    self.add_log(f"「{channel_name}」已開啟禁止儲存內容，已略過。")
                    continue
                state_dir = download_root / sanitize_name(channel_name)
                messages = await client.get_messages(entity, ids=msg_ids)
                for msg in messages:
                    if msg and is_video_message(msg) and not getattr(msg, "noforwards", False):
                        dest_dir = resolve_dest_dir(download_root, channel_name, msg, rules, classify_mode)
                        entries.append((msg, state_dir, dest_dir))

            if not entries:
                self.job["phase"] = "done"
                self.add_log("沒有可下載的影片。")
                return

            self.add_log(f"已準備 {len(entries)} 支勾選影片，開始下載...")
            await self._download_message_list(client, entries, delay, req.force)
        except Exception as exc:
            self.job["phase"] = "error"
            self.job["error"] = str(exc)
            self.add_log(f"下載發生錯誤：{exc}")
        finally:
            self.job["running"] = False

    async def _download_worker(self, req: DownloadRequest) -> None:
        cfg = read_env_config()
        download_root = resolve_download_root(cfg["download_dir"])
        delay = cfg["download_delay"]

        try:
            client = await self.ensure_client()
            entity = await client.get_entity(req.channel_id)
            channel_name = get_chat_display_name(entity)
            self.job["channel_name"] = channel_name

            if getattr(entity, "noforwards", False):
                msg = f"「{channel_name}」已開啟禁止儲存內容，無法下載。"
                self.job["phase"] = "error"
                self.job["error"] = msg
                self.add_log(msg)
                return

            channel_dir = download_root / sanitize_name(channel_name)
            channel_dir.mkdir(parents=True, exist_ok=True)
            state_file = channel_dir / STATE_FILENAME
            downloaded_ids = set() if req.force else load_downloaded_ids(state_file)

            self.add_log(f"開始掃描「{channel_name}」的影片訊息...")
            ad_cfg = self.index_db.get_ad_settings()
            skipped_ads = 0
            targets = []
            async for message in client.iter_messages(entity):
                if not is_video_message(message) or getattr(message, "noforwards", False):
                    continue
                if not req.force and message.id in downloaded_ids:
                    if req.limit is not None and len(targets) >= req.limit:
                        break
                    continue
                if self._is_message_ad(message, ad_cfg):
                    skipped_ads += 1
                    continue
                targets.append(message)
                if req.limit is not None and len(targets) >= req.limit:
                    break

            if skipped_ads:
                self.add_log(f"已自動略過 {skipped_ads} 支廣告/推廣影片。")

            if not targets:
                self.job["phase"] = "done"
                self.add_log(f"「{channel_name}」沒有需要下載的新影片。")
                return

            targets.reverse()
            classify_mode = cfg["classify_mode"]
            rules = self.index_db.list_rules()
            self.add_log(f"共找到 {len(targets)} 支待下載影片。")
            await self._download_message_list(
                client,
                [
                    (msg, channel_dir, resolve_dest_dir(download_root, channel_name, msg, rules, classify_mode))
                    for msg in targets
                ],
                delay,
                req.force,
            )
        except Exception as exc:
            self.job["phase"] = "error"
            self.job["error"] = str(exc)
            self.add_log(f"下載發生錯誤：{exc}")
        finally:
            self.job["running"] = False

    async def check_watchlist(self) -> dict[str, Any]:
        """掃描常用頻道的最新影片，命中關注規則時加入待確認通知清單（不自動下載）。"""
        rules = self.index_db.list_watchlist_rules()
        if not rules:
            return {"new_hits": 0, "total_hits": len(self.index_db.list_watchlist_hits())}

        fav_ids = load_favorites()
        if not fav_ids:
            return {"new_hits": 0, "total_hits": len(self.index_db.list_watchlist_hits())}

        client = await self.ensure_client()
        if not await client.is_user_authorized():
            raise HTTPException(status_code=401, detail="請先登入 Telegram 帳號")

        cfg = read_env_config()
        download_root = resolve_download_root(cfg["download_dir"])
        downloaded_cache: dict[str, set[int]] = {}
        ad_cfg = self.index_db.get_ad_settings()
        candidates: list[dict[str, Any]] = []

        for cid in fav_ids:
            try:
                entity = await client.get_entity(cid)
            except Exception:
                continue
            if getattr(entity, "noforwards", False):
                continue
            async for msg in client.iter_messages(entity, limit=25, filter=InputMessagesFilterVideo):
                item = self._serialize_video_message(msg, entity, download_root, downloaded_cache)
                if not item or item["downloaded"]:
                    continue
                if self.index_db.is_ad_content(
                    item["full_caption"], item["filename"], item["duration"], item["has_url_button"], ad_cfg
                ):
                    continue
                haystack = f"{item['full_caption']} {item['filename']}".lower()
                haystack_sc = zhconv.convert(haystack, "zh-cn")
                for r in rules:
                    min_dur = int(r.get("min_duration") or 0)
                    if min_dur > 0 and item["duration"] < min_dur:
                        continue
                    kw = str(r["keyword"]).strip().lower()
                    kw_sc = zhconv.convert(kw, "zh-cn")
                    if kw in haystack or kw_sc in haystack_sc:
                        candidates.append(
                            {
                                "channel_id": item["channel_id"],
                                "message_id": item["message_id"],
                                "channel_name": item["channel_name"],
                                "title": item["title"],
                                "filename": item["filename"],
                                "date_str": item["date"],
                                "size": item["size"],
                                "duration": item["duration"],
                                "matched_keyword": r["keyword"],
                            }
                        )
                        break

        new_count = self.index_db.add_watchlist_hits(candidates)
        if new_count > 0:
            self.add_log(f"關注清單發現 {new_count} 支符合條件的新影片，請於「關注通知」確認。")
            if callable(self.notify_callback):
                try:
                    self.notify_callback(
                        "Telegram 關注清單有新影片",
                        f"發現 {new_count} 支符合關鍵字的新影片，點擊系統匣可查看。",
                    )
                except Exception:
                    pass
        return {"new_hits": new_count, "total_hits": len(self.index_db.list_watchlist_hits())}

    async def _watchlist_loop(self) -> None:
        while True:
            await asyncio.sleep(900)  # 每 15 分鐘背景檢查一次關注清單
            try:
                cfg = read_env_config()
                if cfg["configured"] and self.cached_authorized:
                    await self.check_watchlist()
            except asyncio.CancelledError:
                break
            except Exception:
                pass


manager = TelegramManager()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    manager.watchlist_task = asyncio.create_task(manager._watchlist_loop())
    yield
    if manager.watchlist_task and not manager.watchlist_task.done():
        manager.watchlist_task.cancel()
        try:
            await manager.watchlist_task
        except asyncio.CancelledError:
            pass
    await manager.disconnect()


app = FastAPI(title="Telegram 影片下載管理介面", lifespan=lifespan)
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/status")
async def api_status() -> dict[str, Any]:
    return await manager.get_status()


@app.post("/api/config")
async def api_save_config(payload: ConfigPayload) -> dict[str, bool]:
    await manager.save_config(payload)
    return {"ok": True}


@app.post("/api/auth/send-code")
async def api_send_code(payload: PhonePayload) -> dict[str, str]:
    return await manager.send_code(payload.phone)


@app.post("/api/auth/verify")
async def api_verify(payload: VerifyPayload) -> dict[str, str]:
    return await manager.verify_code(payload.code, payload.password)


@app.get("/api/dialogs")
async def api_dialogs() -> dict[str, Any]:
    return {"items": await manager.list_dialogs()}


@app.post("/api/channels/join")
async def api_join_channel(payload: JoinTargetRequest) -> dict[str, Any]:
    return await manager.join_by_target(payload.target)


@app.post("/api/download/by-link")
async def api_download_by_link(payload: LinkDownloadRequest) -> dict[str, Any]:
    return await manager.download_by_link(payload.url, payload.force)


@app.post("/api/favorites/toggle")
async def api_toggle_favorite(payload: FavoritePayload) -> dict[str, bool]:
    return {"favorite": manager.toggle_favorite(payload.channel_id)}


@app.post("/api/favorites/sync")
async def api_sync_favorites(payload: SyncFavoritesRequest) -> dict[str, Any]:
    return await manager.sync_favorites(payload)


@app.post("/api/videos/search")
async def api_search_videos(payload: SearchVideosRequest) -> dict[str, Any]:
    return {"items": await manager.search_videos(payload)}


@app.post("/api/index/sync")
async def api_index_sync(payload: IndexSyncRequest) -> dict[str, bool]:
    await manager.start_index_sync(payload)
    return {"ok": True}


@app.get("/api/index/stats")
async def api_index_stats() -> dict[str, Any]:
    return manager.index_db.get_stats()


@app.post("/api/index/clear")
async def api_index_clear() -> dict[str, bool]:
    manager.index_db.clear_index()
    return {"ok": True}


@app.get("/api/rules")
async def api_list_rules() -> dict[str, Any]:
    return {"items": manager.index_db.list_rules()}


@app.post("/api/rules")
async def api_add_rule(payload: RulePayload) -> dict[str, Any]:
    try:
        return {"item": manager.index_db.add_rule(payload.keyword, payload.category)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/rules/{rule_id}")
async def api_delete_rule(rule_id: int) -> dict[str, bool]:
    return {"ok": manager.index_db.delete_rule(rule_id)}


@app.get("/api/ad-filter")
async def api_get_ad_filter() -> dict[str, Any]:
    return manager.index_db.get_ad_settings()


@app.post("/api/ad-filter/settings")
async def api_update_ad_filter(payload: AdSettingsPayload) -> dict[str, Any]:
    return manager.index_db.update_ad_settings(
        payload.enabled, payload.filter_url_buttons, payload.min_duration
    )


@app.post("/api/ad-filter/keywords")
async def api_add_ad_keyword(payload: ExcludeKeywordPayload) -> dict[str, Any]:
    try:
        return {"item": manager.index_db.add_exclude_keyword(payload.keyword)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/ad-filter/keywords/{kw_id}")
async def api_delete_ad_keyword(kw_id: int) -> dict[str, bool]:
    return {"ok": manager.index_db.delete_exclude_keyword(kw_id)}


@app.post("/api/download/selected")
async def api_download_selected(payload: SelectedDownloadRequest) -> dict[str, Any]:
    return await manager.start_selected_download(payload)


@app.post("/api/download/start")
async def api_download_start(payload: DownloadRequest) -> dict[str, Any]:
    return await manager.start_download(payload)


@app.post("/api/queue/remove")
async def api_queue_remove(payload: QueueRemovePayload) -> dict[str, bool]:
    return {"ok": manager.remove_queue_item(payload.task_id)}


@app.post("/api/queue/clear")
async def api_queue_clear() -> dict[str, int]:
    return {"cleared": manager.clear_queue()}


@app.post("/api/download/stop")
async def api_download_stop() -> dict[str, bool]:
    await manager.stop_download()
    return {"ok": True}


@app.post("/api/logs/clear")
async def api_clear_logs() -> dict[str, bool]:
    manager.logs.clear()
    return {"ok": True}


@app.post("/api/history/clear")
async def api_clear_history(payload: FolderPayload) -> dict[str, Any]:
    cfg = read_env_config()
    root = resolve_download_root(cfg["download_dir"])
    cleared = 0
    if not root.exists():
        return {"ok": True, "cleared": 0}

    if payload.folder:
        target_dir = safe_child_path(root, payload.folder)
        state_file = target_dir / STATE_FILENAME
        if state_file.is_file():
            state_file.unlink()
            cleared = 1
    else:
        for entry in root.iterdir():
            if not entry.is_dir():
                continue
            state_file = entry / STATE_FILENAME
            if state_file.is_file():
                state_file.unlink()
                cleared += 1
    return {"ok": True, "cleared": cleared}


@app.get("/api/downloads")
async def api_list_downloads() -> dict[str, Any]:
    cfg = read_env_config()
    root = resolve_download_root(cfg["download_dir"])
    folders: list[dict[str, Any]] = []

    if root.exists():
        dir_candidates = [
            p for p in sorted(root.rglob("*"), key=lambda x: str(x.relative_to(root)).lower())
            if p.is_dir()
        ]
        for entry in dir_candidates:
            rel_folder = entry.relative_to(root).as_posix()
            files = []
            total_size = 0
            for file_path in sorted(
                entry.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True
            ):
                if not file_path.is_file():
                    continue
                if file_path.name == STATE_FILENAME or file_path.suffix == ".part" or file_path.name.endswith(".part.meta.json"):
                    continue
                stat = file_path.stat()
                total_size += stat.st_size
                files.append(
                    {
                        "name": file_path.name,
                        "size": stat.st_size,
                        "mtime": datetime.fromtimestamp(stat.st_mtime).strftime(
                            "%Y-%m-%d %H:%M"
                        ),
                    }
                )
            if files or len(entry.relative_to(root).parts) == 1:
                folders.append(
                    {
                        "folder": rel_folder,
                        "file_count": len(files),
                        "total_size": total_size,
                        "files": files,
                    }
                )
    return {"root": str(root), "folders": folders}


@app.post("/api/downloads/rename")
async def api_rename_file(payload: RenameFilePayload) -> dict[str, bool]:
    cfg = read_env_config()
    root = resolve_download_root(cfg["download_dir"])
    src = safe_child_path(root, payload.folder, payload.filename)
    if not src.is_file():
        raise HTTPException(status_code=404, detail="檔案不存在")
    new_stem = sanitize_name(Path(payload.new_name).stem or payload.new_name, max_len=120)
    ext = Path(payload.new_name).suffix or src.suffix
    dest = safe_child_path(root, payload.folder, f"{new_stem}{ext}")
    if dest.exists() and dest != src:
        raise HTTPException(status_code=409, detail="目標檔名已存在")
    src.rename(dest)
    return {"ok": True}


@app.post("/api/downloads/move")
async def api_move_file(payload: MoveFilePayload) -> dict[str, bool]:
    cfg = read_env_config()
    root = resolve_download_root(cfg["download_dir"])
    src = safe_child_path(root, payload.folder, payload.filename)
    if not src.is_file():
        raise HTTPException(status_code=404, detail="檔案不存在")
    clean_target = "/".join(
        sanitize_name(part) for part in payload.target_folder.replace("\\", "/").split("/") if part.strip()
    )
    if not clean_target:
        raise HTTPException(status_code=400, detail="請輸入有效的目標分類資料夾名稱")
    dest_dir = safe_child_path(root, clean_target)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = safe_child_path(root, clean_target, src.name)
    if dest.exists():
        raise HTTPException(status_code=409, detail="目標資料夾已有同名檔案")
    src.rename(dest)
    return {"ok": True}


@app.post("/api/downloads/open-folder")
async def api_open_folder(payload: FolderPayload) -> dict[str, bool]:
    cfg = read_env_config()
    root = resolve_download_root(cfg["download_dir"])
    target = safe_child_path(root, payload.folder) if payload.folder else root
    if not target.exists():
        raise HTTPException(status_code=404, detail="資料夾不存在")
    if hasattr(os, "startfile"):
        os.startfile(str(target))
    return {"ok": True}


@app.post("/api/downloads/delete-file")
async def api_delete_file(payload: DeleteFilePayload) -> dict[str, bool]:
    cfg = read_env_config()
    root = resolve_download_root(cfg["download_dir"])
    target = safe_child_path(root, payload.folder, payload.filename)
    if not target.is_file():
        raise HTTPException(status_code=404, detail="檔案不存在")
    target.unlink()
    return {"ok": True}


@app.post("/api/downloads/batch-delete")
async def api_batch_delete(payload: BatchDeletePayload) -> dict[str, int]:
    cfg = read_env_config()
    root = resolve_download_root(cfg["download_dir"])
    deleted = 0
    for f in payload.files:
        try:
            target = safe_child_path(root, f.folder, f.filename)
            if target.is_file():
                target.unlink()
                deleted += 1
        except HTTPException:
            continue
    return {"deleted": deleted}


@app.post("/api/downloads/batch-move")
async def api_batch_move(payload: BatchMovePayload) -> dict[str, int]:
    cfg = read_env_config()
    root = resolve_download_root(cfg["download_dir"])
    clean_target = "/".join(
        sanitize_name(part) for part in payload.target_folder.replace("\\", "/").split("/") if part.strip()
    )
    if not clean_target:
        raise HTTPException(status_code=400, detail="請輸入有效的目標分類資料夾名稱")
    dest_dir = safe_child_path(root, clean_target)
    dest_dir.mkdir(parents=True, exist_ok=True)
    moved = 0
    for f in payload.files:
        try:
            src = safe_child_path(root, f.folder, f.filename)
            if not src.is_file():
                continue
            dest = safe_child_path(root, clean_target, src.name)
            if not dest.exists():
                src.rename(dest)
                moved += 1
        except HTTPException:
            continue
    return {"moved": moved}


@app.get("/api/watchlist")
async def api_get_watchlist() -> dict[str, Any]:
    return {
        "rules": manager.index_db.list_watchlist_rules(),
        "hits": manager.index_db.list_watchlist_hits(),
    }


@app.post("/api/watchlist/rules")
async def api_add_watchlist_rule(payload: WatchlistRulePayload) -> dict[str, Any]:
    try:
        return {"item": manager.index_db.add_watchlist_rule(payload.keyword, payload.min_duration)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/watchlist/rules/{rule_id}")
async def api_delete_watchlist_rule(rule_id: int) -> dict[str, bool]:
    return {"ok": manager.index_db.delete_watchlist_rule(rule_id)}


@app.post("/api/watchlist/check")
async def api_check_watchlist() -> dict[str, Any]:
    return await manager.check_watchlist()


@app.post("/api/watchlist/dismiss")
async def api_dismiss_watchlist_hit(payload: WatchlistDismissPayload) -> dict[str, bool]:
    return {"ok": manager.index_db.dismiss_watchlist_hit(payload.channel_id, payload.message_id)}


@app.post("/api/watchlist/clear")
async def api_clear_watchlist_hits() -> dict[str, int]:
    return {"cleared": manager.index_db.clear_watchlist_hits()}


@app.get("/api/downloads/stream")
async def api_stream_video(folder: str, filename: str, request: Request):
    """串流播放已下載的影片（支援 HTTP Range 拖曳進度條）。"""
    cfg = read_env_config()
    root = resolve_download_root(cfg["download_dir"])
    target = safe_child_path(root, folder, filename)
    if not target.is_file():
        raise HTTPException(status_code=404, detail="檔案不存在")

    file_size = target.stat().st_size
    media_type = mimetypes.guess_type(str(target))[0] or "video/mp4"
    range_header = request.headers.get("range")

    if not range_header:
        return FileResponse(target, media_type=media_type)

    match = re.match(r"bytes=(\d*)-(\d*)", range_header)
    if not match:
        return FileResponse(target, media_type=media_type)

    start = int(match.group(1)) if match.group(1) else 0
    end = int(match.group(2)) if match.group(2) else file_size - 1
    end = min(end, file_size - 1)
    if start > end or start >= file_size:
        raise HTTPException(status_code=416, detail="Range 不在檔案範圍內")

    chunk_len = end - start + 1

    def iter_file():
        with target.open("rb") as fp:
            fp.seek(start)
            remaining = chunk_len
            while remaining > 0:
                data = fp.read(min(256 * 1024, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(chunk_len),
    }
    return StreamingResponse(iter_file(), status_code=206, media_type=media_type, headers=headers)


if __name__ == "__main__":
    uvicorn.run("web_app:app", host="127.0.0.1", port=8766, reload=False)
