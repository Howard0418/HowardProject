"""本機 SQLite 影片索引與自動分類規則模組。"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3
from typing import Any

import zhconv

HASHTAG_RE = re.compile(r"#([^\s#.,!?;:()\[\]{}\"'<>]+)")
DEFAULT_AD_KEYWORDS = [
    "廣告",
    "推廣",
    "贊助",
    "商務合作",
    "招商",
    "代理",
    "點擊進入",
    "福利群",
    "免費領取",
    "博彩",
]


def extract_hashtags(text: str) -> list[str]:
    """從貼文文字中擷取不重複的 #標籤。"""
    if not text:
        return []
    seen: list[str] = []
    for tag in HASHTAG_RE.findall(text):
        clean = tag.strip()
        if clean and clean not in seen:
            seen.append(clean)
    return seen


class VideoIndexDB:
    """管理本機影片索引資料庫與分類規則。"""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS videos (
                    channel_id INTEGER NOT NULL,
                    message_id INTEGER NOT NULL,
                    channel_name TEXT NOT NULL,
                    date_ts REAL NOT NULL,
                    date_str TEXT NOT NULL,
                    caption TEXT NOT NULL,
                    caption_sc TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    filename_sc TEXT NOT NULL,
                    file_unique_id TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    duration INTEGER NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    hashtags TEXT NOT NULL,
                    has_url_button INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (channel_id, message_id)
                );
                CREATE INDEX IF NOT EXISTS idx_videos_date ON videos(date_ts DESC);
                CREATE INDEX IF NOT EXISTS idx_videos_uid ON videos(file_unique_id);

                CREATE TABLE IF NOT EXISTS index_meta (
                    channel_id INTEGER PRIMARY KEY,
                    channel_name TEXT NOT NULL,
                    last_msg_id INTEGER NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS category_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    keyword TEXT NOT NULL UNIQUE,
                    category TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ad_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    enabled INTEGER NOT NULL DEFAULT 1,
                    filter_url_buttons INTEGER NOT NULL DEFAULT 1,
                    min_duration INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS exclude_keywords (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    keyword TEXT NOT NULL UNIQUE
                );

                CREATE TABLE IF NOT EXISTS watchlist_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    keyword TEXT NOT NULL UNIQUE,
                    min_duration INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS watchlist_hits (
                    channel_id INTEGER NOT NULL,
                    message_id INTEGER NOT NULL,
                    channel_name TEXT NOT NULL,
                    title TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    date_str TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    duration INTEGER NOT NULL,
                    matched_keyword TEXT NOT NULL,
                    dismissed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (channel_id, message_id)
                );
                """
            )
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(videos)").fetchall()
            }
            if "has_url_button" not in cols:
                conn.execute(
                    "ALTER TABLE videos ADD COLUMN has_url_button INTEGER NOT NULL DEFAULT 0"
                )

            if conn.execute("SELECT COUNT(*) FROM ad_settings").fetchone()[0] == 0:
                conn.execute(
                    "INSERT INTO ad_settings (id, enabled, filter_url_buttons, min_duration) VALUES (1, 1, 1, 0)"
                )
            if conn.execute("SELECT COUNT(*) FROM exclude_keywords").fetchone()[0] == 0:
                conn.executemany(
                    "INSERT OR IGNORE INTO exclude_keywords (keyword) VALUES (?)",
                    [(kw,) for kw in DEFAULT_AD_KEYWORDS],
                )

    def get_last_msg_id(self, channel_id: int) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT last_msg_id FROM index_meta WHERE channel_id = ?",
                (channel_id,),
            ).fetchone()
            return int(row["last_msg_id"]) if row else 0

    def upsert_channel_batch(
        self,
        channel_id: int,
        channel_name: str,
        rows: list[dict[str, Any]],
        max_msg_id: int,
    ) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            if rows:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO videos (
                        channel_id, message_id, channel_name, date_ts, date_str,
                        caption, caption_sc, filename, filename_sc,
                        file_unique_id, size, duration, width, height, hashtags, has_url_button
                    ) VALUES (
                        :channel_id, :message_id, :channel_name, :date_ts, :date_str,
                        :caption, :caption_sc, :filename, :filename_sc,
                        :file_unique_id, :size, :duration, :width, :height, :hashtags, :has_url_button
                    )
                    """,
                    rows,
                )
            prev_id = self.get_last_msg_id(channel_id)
            conn.execute(
                """
                INSERT OR REPLACE INTO index_meta (channel_id, channel_name, last_msg_id, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (channel_id, channel_name, max(prev_id, max_msg_id), now),
            )
        return len(rows)

    def clear_index(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM videos")
            conn.execute("DELETE FROM index_meta")

    def get_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            total_videos = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
            total_channels = conn.execute("SELECT COUNT(*) FROM index_meta").fetchone()[0]
            last_row = conn.execute(
                "SELECT MAX(updated_at) AS last_updated FROM index_meta"
            ).fetchone()
            tag_rows = conn.execute("SELECT hashtags FROM videos WHERE hashtags != '[]'").fetchall()

        tag_counter: Counter[str] = Counter()
        for r in tag_rows:
            try:
                for t in json.loads(r["hashtags"]):
                    tag_counter[t] += 1
            except (ValueError, TypeError):
                continue

        return {
            "total_videos": total_videos,
            "total_channels": total_channels,
            "last_updated": last_row["last_updated"] if last_row and last_row["last_updated"] else None,
            "top_hashtags": [{"tag": k, "count": v} for k, v in tag_counter.most_common(40)],
        }

    def search(
        self,
        query: str = "",
        scope: str = "all",
        channel_id: int | None = None,
        fav_ids: set[int] | None = None,
        min_duration: int | None = None,
        max_duration: int | None = None,
        min_size_mb: float | None = None,
        hashtag: str = "",
        only_undownloaded: bool = False,
        downloaded_by_channel: dict[str, set[int]] | None = None,
        sanitize_fn: Any = None,
        sort_by: str = "date_desc",
        limit: int = 80,
        filter_ads: bool = True,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if scope == "channel" and channel_id is not None:
            clauses.append("channel_id = ?")
            params.append(channel_id)
        elif scope == "favorites":
            if not fav_ids:
                return []
            placeholders = ",".join("?" for _ in fav_ids)
            clauses.append(f"channel_id IN ({placeholders})")
            params.extend(sorted(fav_ids))

        clean_query = query.strip()
        if clean_query:
            tokens = [t for t in clean_query.split() if t]
            for token in tokens:
                sc_token = zhconv.convert(token, "zh-cn")
                like_orig = f"%{token.lower()}%"
                like_sc = f"%{sc_token.lower()}%"
                clauses.append(
                    "(LOWER(caption) LIKE ? OR LOWER(caption_sc) LIKE ? "
                    "OR LOWER(filename) LIKE ? OR LOWER(filename_sc) LIKE ?)"
                )
                params.extend([like_orig, like_sc, like_orig, like_sc])

        if min_duration is not None and min_duration > 0:
            clauses.append("duration >= ?")
            params.append(min_duration)
        if max_duration is not None and max_duration > 0:
            clauses.append("duration <= ?")
            params.append(max_duration)
        if min_size_mb is not None and min_size_mb > 0:
            clauses.append("size >= ?")
            params.append(int(min_size_mb * 1024 * 1024))
        if hashtag.strip():
            clean_tag = hashtag.strip().lstrip("#")
            clauses.append("hashtags LIKE ?")
            params.append(f'%"{clean_tag}"%')

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        order_map = {
            "date_desc": "date_ts DESC",
            "size_desc": "size DESC, date_ts DESC",
            "duration_desc": "duration DESC, date_ts DESC",
        }
        order_sql = order_map.get(sort_by, "date_ts DESC")
        fetch_limit = limit * 4 if (only_undownloaded or filter_ads) else limit
        ad_cfg = self.get_ad_settings() if filter_ads else {"enabled": False}

        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM videos {where_sql} ORDER BY {order_sql} LIMIT ?",
                [*params, fetch_limit],
            ).fetchall()

            uid_counts: dict[str, int] = {}
            uids = {r["file_unique_id"] for r in rows if r["file_unique_id"]}
            if uids:
                placeholders = ",".join("?" for _ in uids)
                for cnt_row in conn.execute(
                    f"SELECT file_unique_id, COUNT(*) AS c FROM videos "
                    f"WHERE file_unique_id IN ({placeholders}) GROUP BY file_unique_id",
                    list(uids),
                ):
                    uid_counts[cnt_row["file_unique_id"]] = int(cnt_row["c"])

        dl_map = downloaded_by_channel or {}
        results: list[dict[str, Any]] = []
        for r in rows:
            folder_key = sanitize_fn(r["channel_name"]) if sanitize_fn else r["channel_name"]
            is_downloaded = r["message_id"] in dl_map.get(folder_key, set())
            if only_undownloaded and is_downloaded:
                continue
            if ad_cfg.get("enabled") and self.is_ad_content(
                caption=r["caption"],
                filename=r["filename"],
                duration=r["duration"],
                has_url_button=bool(r["has_url_button"]),
                ad_cfg=ad_cfg,
            ):
                continue

            full_caption = r["caption"] or ""
            first_line = full_caption.splitlines()[0].strip() if full_caption else ""
            display_title = first_line[:90] + ("..." if len(first_line) > 90 else "")
            short_caption = full_caption.replace("\n", " ").strip()
            if len(short_caption) > 140:
                short_caption = short_caption[:137] + "..."

            try:
                tags = json.loads(r["hashtags"])
            except (ValueError, TypeError):
                tags = []

            results.append(
                {
                    "channel_id": r["channel_id"],
                    "channel_name": r["channel_name"],
                    "message_id": r["message_id"],
                    "date": r["date_str"],
                    "date_ts": r["date_ts"],
                    "title": display_title or r["filename"],
                    "caption": short_caption,
                    "filename": r["filename"],
                    "size": r["size"],
                    "duration": r["duration"],
                    "width": r["width"],
                    "height": r["height"],
                    "hashtags": tags,
                    "is_duplicate": uid_counts.get(r["file_unique_id"], 0) > 1,
                    "noforwards": False,
                    "downloaded": is_downloaded,
                }
            )
            if len(results) >= limit:
                break

        return results

    def list_rules(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, keyword, category FROM category_rules ORDER BY id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def add_rule(self, keyword: str, category: str) -> dict[str, Any]:
        kw = keyword.strip()
        cat = category.strip()
        if not kw or not cat:
            raise ValueError("關鍵字與分類名稱不可為空")
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO category_rules (keyword, category) VALUES (?, ?)",
                (kw, cat),
            )
            row = conn.execute(
                "SELECT id, keyword, category FROM category_rules WHERE keyword = ?",
                (kw,),
            ).fetchone()
            return dict(row)

    def delete_rule(self, rule_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM category_rules WHERE id = ?", (rule_id,))
            return cur.rowcount > 0

    def get_ad_settings(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT enabled, filter_url_buttons, min_duration FROM ad_settings WHERE id = 1"
            ).fetchone()
            kw_rows = conn.execute(
                "SELECT id, keyword FROM exclude_keywords ORDER BY id DESC"
            ).fetchall()
        return {
            "enabled": bool(row["enabled"]) if row else True,
            "filter_url_buttons": bool(row["filter_url_buttons"]) if row else True,
            "min_duration": int(row["min_duration"]) if row else 0,
            "keywords": [dict(k) for k in kw_rows],
        }

    def update_ad_settings(
        self, enabled: bool, filter_url_buttons: bool, min_duration: int
    ) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                "UPDATE ad_settings SET enabled = ?, filter_url_buttons = ?, min_duration = ? WHERE id = 1",
                (1 if enabled else 0, 1 if filter_url_buttons else 0, max(0, min_duration)),
            )
        return self.get_ad_settings()

    def add_exclude_keyword(self, keyword: str) -> dict[str, Any]:
        kw = keyword.strip()
        if not kw:
            raise ValueError("排除關鍵字不可為空")
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO exclude_keywords (keyword) VALUES (?)",
                (kw,),
            )
            row = conn.execute(
                "SELECT id, keyword FROM exclude_keywords WHERE keyword = ?",
                (kw,),
            ).fetchone()
            return dict(row)

    def delete_exclude_keyword(self, kw_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM exclude_keywords WHERE id = ?", (kw_id,))
            return cur.rowcount > 0

    def is_ad_content(
        self,
        caption: str,
        filename: str,
        duration: int,
        has_url_button: bool,
        ad_cfg: dict[str, Any] | None = None,
    ) -> bool:
        """判斷影片貼文是否命中廣告/推廣過濾規則。"""
        cfg = ad_cfg or self.get_ad_settings()
        if not cfg.get("enabled"):
            return False
        if cfg.get("filter_url_buttons") and has_url_button:
            return True
        min_dur = int(cfg.get("min_duration") or 0)
        if min_dur > 0 and duration > 0 and duration < min_dur:
            return True

        text = f"{caption or ''} {filename or ''}".lower()
        text_sc = zhconv.convert(text, "zh-cn")
        for kw_item in cfg.get("keywords", []):
            kw = str(kw_item["keyword"] if isinstance(kw_item, dict) else kw_item).strip().lower()
            if not kw:
                continue
            kw_sc = zhconv.convert(kw, "zh-cn")
            if kw in text or kw_sc in text_sc:
                return True
        return False

    def list_watchlist_rules(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, keyword, min_duration FROM watchlist_rules ORDER BY id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def add_watchlist_rule(self, keyword: str, min_duration: int = 0) -> dict[str, Any]:
        kw = keyword.strip()
        if not kw:
            raise ValueError("關注關鍵字不可為空")
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO watchlist_rules (keyword, min_duration) VALUES (?, ?)",
                (kw, max(0, min_duration)),
            )
            row = conn.execute(
                "SELECT id, keyword, min_duration FROM watchlist_rules WHERE keyword = ?",
                (kw,),
            ).fetchone()
            return dict(row)

    def delete_watchlist_rule(self, rule_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM watchlist_rules WHERE id = ?", (rule_id,))
            return cur.rowcount > 0

    def add_watchlist_hits(self, hits: list[dict[str, Any]]) -> int:
        if not hits:
            return 0
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        inserted = 0
        with self._connect() as conn:
            for h in hits:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO watchlist_hits (
                        channel_id, message_id, channel_name, title, filename,
                        date_str, size, duration, matched_keyword, dismissed, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                    """,
                    (
                        h["channel_id"],
                        h["message_id"],
                        h["channel_name"],
                        h["title"],
                        h["filename"],
                        h["date_str"],
                        h["size"],
                        h["duration"],
                        h["matched_keyword"],
                        now,
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
        return inserted

    def list_watchlist_hits(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT channel_id, message_id, channel_name, title, filename,
                       date_str, size, duration, matched_keyword, created_at
                FROM watchlist_hits
                WHERE dismissed = 0
                ORDER BY created_at DESC, message_id DESC
                LIMIT 100
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def dismiss_watchlist_hit(self, channel_id: int, message_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE watchlist_hits SET dismissed = 1 WHERE channel_id = ? AND message_id = ?",
                (channel_id, message_id),
            )
            return cur.rowcount > 0

    def clear_watchlist_hits(self) -> int:
        with self._connect() as conn:
            cur = conn.execute("UPDATE watchlist_hits SET dismissed = 1 WHERE dismissed = 0")
            return cur.rowcount
