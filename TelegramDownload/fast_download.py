"""多連線分段並行下載模組（支援真正斷點續傳與大型影片加速）。"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Callable

from telethon import TelegramClient
from telethon.errors import FileReferenceExpiredError, FloodWaitError
from telethon.tl.custom.message import Message
from telethon.tl.functions.upload import GetFileRequest
from telethon.tl.types import InputDocumentFileLocation
from telethon.tl.types.upload import FileCdnRedirect

CHUNK_SIZE = 512 * 1024  # Telegram upload.getFile 安全最大區塊 (512 KB)
MIN_PARALLEL_SIZE = 2 * 1024 * 1024  # 小於 2 MB 直接使用標準單線下載


def _load_resume_state(meta_path: Path, doc_id: int, total_size: int) -> set[int]:
    if not meta_path.exists():
        return set()
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        if data.get("doc_id") == doc_id and data.get("size") == total_size:
            return {int(x) for x in data.get("done", [])}
    except (OSError, ValueError, TypeError):
        pass
    return set()


def _save_resume_state(meta_path: Path, doc_id: int, total_size: int, done: set[int]) -> None:
    try:
        meta_path.write_text(
            json.dumps({"doc_id": doc_id, "size": total_size, "done": sorted(done)}),
            encoding="utf-8",
        )
    except OSError:
        pass


async def parallel_download_media(
    client: TelegramClient,
    message: Message,
    dest_path: Path,
    progress_callback: Callable[[int, int], None] | None = None,
    workers: int = 3,
) -> bool:
    """使用多連線分段下載大型影片，支援斷點續傳，失敗或小檔案時退回標準下載。"""
    doc = message.video or message.document
    total_size = getattr(doc, "size", 0) or 0

    if not doc or total_size < MIN_PARALLEL_SIZE or workers <= 1:
        result = await client.download_media(
            message,
            file=str(dest_path),
            progress_callback=progress_callback,
        )
        return bool(result and dest_path.exists())

    meta_path = dest_path.with_suffix(dest_path.suffix + ".meta.json")
    completed_offsets = (
        _load_resume_state(meta_path, doc.id, total_size)
        if dest_path.exists()
        else set()
    )

    all_offsets = list(range(0, total_size, CHUNK_SIZE))
    pending_offsets = [off for off in all_offsets if off not in completed_offsets]

    if not pending_offsets and dest_path.exists() and dest_path.stat().st_size == total_size:
        meta_path.unlink(missing_ok=True)
        return True

    location = InputDocumentFileLocation(
        id=doc.id,
        access_hash=doc.access_hash,
        file_reference=doc.file_reference,
        thumb_size="",
    )
    dc_id = doc.dc_id

    offsets: asyncio.Queue[int] = asyncio.Queue()
    for offset in pending_offsets:
        offsets.put_nowait(offset)

    senders = []
    received = min(total_size, len(completed_offsets) * CHUNK_SIZE)
    if progress_callback and received > 0:
        progress_callback(received, total_size)

    write_lock = asyncio.Lock()
    fallback_needed = False
    chunks_since_save = 0

    try:
        for _ in range(workers):
            sender = await client._borrow_exported_sender(dc_id)
            senders.append(sender)

        file_mode = "r+b" if (dest_path.exists() and completed_offsets) else "wb"
        with dest_path.open(file_mode) as fp:
            async def worker(sender) -> None:
                nonlocal received, fallback_needed, chunks_since_save
                while not offsets.empty() and not fallback_needed:
                    try:
                        offset = offsets.get_nowait()
                    except asyncio.QueueEmpty:
                        break

                    while True:
                        try:
                            res = await client._call(
                                sender,
                                GetFileRequest(
                                    location=location,
                                    offset=offset,
                                    limit=CHUNK_SIZE,
                                ),
                            )
                            if isinstance(res, FileCdnRedirect):
                                fallback_needed = True
                                return
                            data = res.bytes
                            async with write_lock:
                                fp.seek(offset)
                                fp.write(data)
                                completed_offsets.add(offset)
                                received = min(total_size, received + len(data))
                                chunks_since_save += 1
                                if chunks_since_save >= 8:
                                    fp.flush()
                                    _save_resume_state(meta_path, doc.id, total_size, completed_offsets)
                                    chunks_since_save = 0
                                if progress_callback:
                                    progress_callback(received, total_size)
                            break
                        except FloodWaitError as exc:
                            await asyncio.sleep(exc.seconds + 1)

            await asyncio.gather(*(worker(s) for s in senders))

        if not fallback_needed and dest_path.exists() and dest_path.stat().st_size > 0:
            meta_path.unlink(missing_ok=True)
            return True
    except asyncio.CancelledError:
        _save_resume_state(meta_path, doc.id, total_size, completed_offsets)
        raise
    except FileReferenceExpiredError:
        _save_resume_state(meta_path, doc.id, total_size, completed_offsets)
        raise
    except Exception:
        fallback_needed = True
    finally:
        for sender in senders:
            try:
                await client._return_exported_sender(sender)
            except Exception:
                pass

    if fallback_needed:
        meta_path.unlink(missing_ok=True)
        if dest_path.exists():
            dest_path.unlink(missing_ok=True)
        result = await client.download_media(
            message,
            file=str(dest_path),
            progress_callback=progress_callback,
        )
        return bool(result and dest_path.exists())

    return False
