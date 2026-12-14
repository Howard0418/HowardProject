"""Telegram 私人頻道/群組影片批次下載工具。"""

from __future__ import annotations

import argparse
import asyncio
import json
import mimetypes
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.errors import ChatForwardsRestrictedError, FloodWaitError
from telethon.tl.custom.dialog import Dialog
from telethon.tl.custom.message import Message
from telethon.tl.types import DocumentAttributeFilename
from tqdm import tqdm

SESSION_NAME = "tg_downloader"
STATE_FILENAME = ".downloaded.json"
INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
GENERIC_STEM_RE = re.compile(
    r"^(video|document|movie|clip|file|media|img|vid|mov|dsc|pxl|screen|record)?[_-]?\d*$",
    re.IGNORECASE,
)


def load_config() -> tuple[int, str, Path, float]:
    """讀取並驗證 .env 設定檔。"""
    load_dotenv()
    raw_id = os.getenv("TG_API_ID", "").strip()
    api_hash = os.getenv("TG_API_HASH", "").strip()
    download_dir = Path(os.getenv("DOWNLOAD_DIR", "downloads").strip() or "downloads")
    raw_delay = os.getenv("DOWNLOAD_DELAY", "1.5").strip()

    if not raw_id or not api_hash or raw_id == "12345678" or api_hash == "your_api_hash_here":
        print("錯誤：尚未設定有效的 TG_API_ID 或 TG_API_HASH。")
        print("請先複製 .env.example 為 .env，並填入從 https://my.telegram.org 取得的憑證。")
        sys.exit(1)

    try:
        api_id = int(raw_id)
    except ValueError:
        print(f"錯誤：TG_API_ID 必須為數字，目前為 '{raw_id}'。")
        sys.exit(1)

    try:
        delay = max(0.0, float(raw_delay))
    except ValueError:
        delay = 1.5

    return api_id, api_hash, download_dir, delay


def sanitize_name(name: str, max_len: int = 80) -> str:
    """清理 Windows 不允許的檔名與資料夾字元。"""
    cleaned = INVALID_FILENAME_CHARS.sub("_", name).strip(" .")
    if not cleaned:
        return "untitled"
    return cleaned[:max_len].rstrip(" .")


def is_video_message(message: Message) -> bool:
    """判斷訊息是否包含影片（排除 GIF 動圖）。"""
    if message.video:
        return True
    if message.document and not message.gif:
        mime = message.document.mime_type or ""
        return mime.startswith("video/")
    return False


def get_video_filename(message: Message) -> str:
    """產生不重複且可讀的影片檔名：{日期}_{msg_id}_{原檔名或標題}{副檔名}。"""
    date_prefix = message.date.strftime("%Y%m%d") if message.date else "00000000"
    doc = message.video or message.document
    orig_name = ""
    if doc and getattr(doc, "attributes", None):
        for attr in doc.attributes:
            if isinstance(attr, DocumentAttributeFilename) and attr.file_name:
                orig_name = attr.file_name
                break

    ext = Path(orig_name).suffix if orig_name else ""
    if not ext and doc and getattr(doc, "mime_type", None):
        ext = mimetypes.guess_extension(doc.mime_type) or ".mp4"
    if not ext:
        ext = ".mp4"

    stem = Path(orig_name).stem.strip() if orig_name else ""
    is_generic = not stem or bool(GENERIC_STEM_RE.match(stem))
    if is_generic and message.text:
        for line in message.text.strip().splitlines():
            clean_line = line.strip()
            if clean_line:
                stem = clean_line[:50]
                break
    safe_stem = sanitize_name(stem) if stem else "video"

    return f"{date_prefix}_{message.id}_{safe_stem}{ext}"


def load_downloaded_ids(state_file: Path) -> set[int]:
    """讀取已下載的訊息 ID 清單。"""
    if not state_file.exists():
        return set()
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
        return {int(item) for item in data}
    except (OSError, ValueError, TypeError):
        return set()


def save_downloaded_ids(state_file: Path, downloaded_ids: set[int]) -> None:
    """將已下載的訊息 ID 清單寫回磁碟。"""
    state_file.write_text(
        json.dumps(sorted(downloaded_ids), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


async def find_target_dialog(client: TelegramClient, query: str | None) -> Dialog | None:
    """搜尋已加入的頻道與群組，並讓使用者選擇目標。"""
    if query is None:
        query = input("請輸入頻道/群組名稱關鍵字（直接按 Enter 列出全部）: ").strip()

    dialogs: list[Dialog] = []
    seen_ids: set[int] = set()
    async for dialog in client.iter_dialogs():
        if not (dialog.is_channel or dialog.is_group):
            continue
        if dialog.id in seen_ids:
            continue
        seen_ids.add(dialog.id)
        name = dialog.name or "(無名稱)"
        if not query or query.lower() in name.lower():
            dialogs.append(dialog)

    if not dialogs:
        print(f"找不到名稱包含「{query}」的已加入頻道或群組。")
        return None

    if len(dialogs) == 1 and query:
        target = dialogs[0]
        print(f"已匹配唯一目標：{target.name} (ID: {target.id})")
        return target

    print("\n符合的頻道 / 群組：")
    for idx, dialog in enumerate(dialogs, start=1):
        kind = "頻道" if dialog.is_channel and not dialog.is_group else "群組"
        print(f"  [{idx}] {dialog.name} ({kind}, ID: {dialog.id})")

    while True:
        choice = input("\n請輸入編號（或輸入 q 取消）: ").strip()
        if choice.lower() == "q":
            return None
        if choice.isdigit():
            pos = int(choice)
            if 1 <= pos <= len(dialogs):
                return dialogs[pos - 1]
        print("輸入無效，請輸入列表中的數字編號。")


def ask_download_limit(cli_limit: int | None, cli_all: bool) -> int | None:
    """決定要下載的影片數量上限（None 代表全部）。"""
    if cli_all:
        return None
    if cli_limit is not None:
        return max(1, cli_limit)

    print("\n請選擇下載模式：")
    print("  [1] 下載全部影片（會自動跳過已下載過的）")
    print("  [2] 只下載最新 N 支影片")
    while True:
        mode = input("請選擇 [1/2]（預設 1）: ").strip() or "1"
        if mode == "1":
            return None
        if mode == "2":
            raw_n = input("請輸入要下載的最新影片數量（例如 10）: ").strip()
            if raw_n.isdigit() and int(raw_n) > 0:
                return int(raw_n)
            print("請輸入大於 0 的整數。")
        else:
            print("請輸入 1 或 2。")


async def download_single_video(
    client: TelegramClient,
    message: Message,
    dest_path: Path,
) -> bool:
    """下載單支影片至暫存檔，完成後再重新命名。"""
    part_path = dest_path.with_suffix(dest_path.suffix + ".part")
    doc = message.video or message.document
    total_size = getattr(doc, "size", 0) or 0

    while True:
        try:
            with tqdm(
                total=total_size,
                unit="B",
                unit_scale=True,
                unit_divisor=1024,
                desc=dest_path.name[:36],
                leave=True,
            ) as pbar:
                def on_progress(received: int, total: int) -> None:
                    if total and pbar.total != total:
                        pbar.total = total
                    pbar.n = received
                    pbar.refresh()

                result = await client.download_media(
                    message,
                    file=str(part_path),
                    progress_callback=on_progress,
                )

            if result and part_path.exists():
                part_path.replace(dest_path)
                return True
            return False
        except FloodWaitError as exc:
            wait_sec = exc.seconds + 1
            print(f"\n觸發 Telegram 速率限制，暫停 {wait_sec} 秒後重試...")
            await asyncio.sleep(wait_sec)
        except ChatForwardsRestrictedError:
            if part_path.exists():
                part_path.unlink(missing_ok=True)
            raise


async def run_downloader(args: argparse.Namespace) -> None:
    """執行主下載流程。"""
    api_id, api_hash, download_root, delay = load_config()

    async with TelegramClient(SESSION_NAME, api_id, api_hash) as client:
        me = await client.get_me()
        print(f"已登入 Telegram：{me.first_name or ''} (@{me.username or me.id})")

        dialog = await find_target_dialog(client, args.channel)
        if dialog is None:
            return

        if getattr(dialog.entity, "noforwards", False):
            print(f"\n提示：「{dialog.name}」已開啟「禁止儲存內容（Protected Content）」，無法下載。")
            return

        limit = ask_download_limit(args.limit, args.all)

        channel_dir = download_root / sanitize_name(dialog.name or str(dialog.id))
        channel_dir.mkdir(parents=True, exist_ok=True)
        state_file = channel_dir / STATE_FILENAME
        downloaded_ids = set() if args.force else load_downloaded_ids(state_file)

        print(f"\n正在掃描「{dialog.name}」的影片訊息...")
        targets: list[Message] = []
        async for message in client.iter_messages(dialog.entity):
            if not is_video_message(message):
                continue
            if getattr(message, "noforwards", False):
                continue
            if not args.force and message.id in downloaded_ids:
                if limit is not None and len(targets) >= limit:
                    break
                continue
            targets.append(message)
            if limit is not None and len(targets) >= limit:
                break

        if not targets:
            print("沒有需要下載的新影片。")
            return

        # 依時間由舊到新下載，方便資料夾順序整理
        targets.reverse()
        print(f"共找到 {len(targets)} 支待下載影片，將儲存至：{channel_dir.resolve()}\n")

        success_count = 0
        for index, message in enumerate(targets, start=1):
            filename = get_video_filename(message)
            dest_path = channel_dir / filename

            if not args.force and dest_path.exists():
                downloaded_ids.add(message.id)
                save_downloaded_ids(state_file, downloaded_ids)
                print(f"[{index}/{len(targets)}] 檔案已存在，略過：{filename}")
                continue

            print(f"[{index}/{len(targets)}] 開始下載：{filename}")
            try:
                ok = await download_single_video(client, message, dest_path)
            except ChatForwardsRestrictedError:
                print(f"此訊息受「禁止儲存內容」保護，停止下載「{dialog.name}」。")
                break

            if ok:
                success_count += 1
                downloaded_ids.add(message.id)
                save_downloaded_ids(state_file, downloaded_ids)
            else:
                print(f"下載失敗（msg_id={message.id}），已略過。")

            if index < len(targets) and delay > 0:
                await asyncio.sleep(delay)

        print(f"\n完成！本次成功下載 {success_count} / {len(targets)} 支影片。")


def parse_args() -> argparse.Namespace:
    """解析命令列參數。"""
    parser = argparse.ArgumentParser(description="Telegram 私人頻道/群組影片批次下載工具")
    parser.add_argument("-c", "--channel", type=str, default=None, help="頻道或群組名稱關鍵字")
    parser.add_argument("-n", "--limit", type=int, default=None, help="只下載最新 N 支影片")
    parser.add_argument("-a", "--all", action="store_true", help="下載全部尚未下載的影片")
    parser.add_argument("-f", "--force", action="store_true", help="忽略已下載紀錄，強制重新下載")
    return parser.parse_args()


def main() -> None:
    """程式進入點。"""
    args = parse_args()
    try:
        asyncio.run(run_downloader(args))
    except KeyboardInterrupt:
        print("\n已由使用者中斷下載。未完成的暫存檔 (.part) 不會被標記為已完成，下次可繼續下載。")


if __name__ == "__main__":
    main()
