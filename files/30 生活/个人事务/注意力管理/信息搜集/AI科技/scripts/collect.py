#!/usr/bin/python3
"""AI 科技雷达：公开 feed/sitemap 收集、原始证据保存、去重和 Markdown 分流。

只使用 Python 标准库，兼容 macOS 自带的 Python 3.9。
"""

import argparse
import datetime as dt
import email.utils
import gzip
import hashlib
import html
import json
import re
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "sources.json"
DATA_DIR = ROOT / "数据"
RAW_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "radar.sqlite3"
REPORT_DIR = ROOT / "报告"
LATEST_REPORT = REPORT_DIR / "最新雷达.md"


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def iso_utc(value: Optional[dt.datetime] = None) -> str:
    current = value or utc_now()
    return current.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def local_time_from_epoch(value: Optional[int]) -> str:
    if not value:
        return "日期未知"
    return dt.datetime.fromtimestamp(value, tz=dt.timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")


def parse_datetime(value: Optional[str]) -> Optional[dt.datetime]:
    if not value:
        return None
    text = value.strip()
    if not text:
        return None

    try:
        parsed = email.utils.parsedate_to_datetime(text)
        if parsed is not None:
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=dt.timezone.utc)
            return parsed.astimezone(dt.timezone.utc)
    except (TypeError, ValueError, OverflowError):
        pass

    candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        parsed = dt.datetime.fromisoformat(candidate)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return None


def epoch_or_none(value: Optional[str]) -> Optional[int]:
    parsed = parse_datetime(value)
    return int(parsed.timestamp()) if parsed else None


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def collapse_space(value: str) -> str:
    return " ".join(value.split())


class PlainTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: List[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self.skip_depth += 1
        elif tag.lower() in {"p", "br", "li", "div", "h1", "h2", "h3"}:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"} and self.skip_depth:
            self.skip_depth -= 1
        elif tag.lower() in {"p", "li", "div"}:
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self.skip_depth:
            self.parts.append(data)


def strip_markup(value: Optional[str], limit: int = 12000) -> str:
    if not value:
        return ""
    parser = PlainTextParser()
    try:
        parser.feed(html.unescape(value))
        text = collapse_space("".join(parser.parts))
    except Exception:
        text = collapse_space(re.sub(r"<[^>]+>", " ", html.unescape(value)))
    return text[:limit]


class PageMetadataParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.title_parts: List[str] = []
        self.meta: Dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        lowered = tag.lower()
        attrs_dict = {str(key).lower(): value or "" for key, value in attrs}
        if lowered == "title":
            self.in_title = True
        elif lowered == "meta":
            key = (attrs_dict.get("property") or attrs_dict.get("name") or "").lower()
            content = attrs_dict.get("content", "")
            if key and content:
                self.meta[key] = content

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)

    def result(self) -> Tuple[str, str]:
        title = self.meta.get("og:title") or self.meta.get("twitter:title") or "".join(self.title_parts)
        summary = self.meta.get("og:description") or self.meta.get("description") or self.meta.get("twitter:description") or ""
        return collapse_space(title), collapse_space(summary)


def element_text(node: ET.Element, names: Iterable[str]) -> str:
    wanted = set(names)
    for child in node.iter():
        if local_name(child.tag) in wanted and child.text:
            value = collapse_space(child.text)
            if value:
                return value
    return ""


def entry_link(node: ET.Element) -> str:
    fallback = ""
    for child in node.iter():
        if local_name(child.tag) != "link":
            continue
        href = (child.attrib.get("href") or "").strip()
        rel = (child.attrib.get("rel") or "alternate").strip().lower()
        if href and rel == "alternate":
            return href
        if href and not fallback:
            fallback = href
        if child.text and not fallback:
            fallback = collapse_space(child.text)
    return fallback


def parse_feed(data: bytes, max_items: int) -> List[Dict[str, str]]:
    root = ET.fromstring(data)
    nodes = [node for node in root.iter() if local_name(node.tag) in {"item", "entry"}]
    items: List[Dict[str, str]] = []
    for node in nodes[:max_items]:
        title = element_text(node, ["title"]) or "（无标题条目）"
        link = entry_link(node)
        external_id = element_text(node, ["guid", "id"]) or link
        published = element_text(node, ["published", "pubDate", "updated", "date"])
        summary = element_text(node, ["description", "summary", "encoded", "content"])
        raw_entry = ET.tostring(node, encoding="unicode")
        if not external_id:
            external_id = hashlib.sha256((title + published + raw_entry).encode("utf-8")).hexdigest()
        items.append(
            {
                "external_id": external_id,
                "title": strip_markup(title, 1000),
                "url": link,
                "published_at": published,
                "summary": strip_markup(summary),
                "raw_entry": raw_entry,
            }
        )
    return items


def slug_title(url: str) -> str:
    tail = url.rstrip("/").rsplit("/", 1)[-1]
    return collapse_space(tail.replace("-", " ").replace("_", " ")).strip().title() or url


def parse_sitemap(data: bytes, include_regex: str, max_items: int) -> List[Dict[str, str]]:
    root = ET.fromstring(data)
    matcher = re.compile(include_regex)
    items: List[Dict[str, str]] = []
    for node in root.iter():
        if local_name(node.tag) != "url":
            continue
        location = element_text(node, ["loc"])
        if not location or not matcher.search(location):
            continue
        modified = element_text(node, ["lastmod"])
        items.append(
            {
                "external_id": location,
                "title": slug_title(location),
                "url": location,
                "published_at": modified,
                "summary": "官方 sitemap 中出现的公告 URL。",
                "raw_entry": ET.tostring(node, encoding="unicode"),
            }
        )
    items.sort(key=lambda item: epoch_or_none(item.get("published_at")) or 0, reverse=True)
    return items[:max_items]


def load_config() -> Dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as handle:
        config = json.load(handle)
    validate_config(config)
    return config


def validate_config(config: Dict[str, Any]) -> None:
    if not isinstance(config.get("system"), dict):
        raise ValueError("sources.json 缺少 system")
    sources = config.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("sources.json 没有来源")
    seen = set()
    for source in sources:
        source_id = source.get("id")
        if not source_id or source_id in seen:
            raise ValueError("来源 id 缺失或重复：%r" % source_id)
        seen.add(source_id)
        if source.get("kind") not in {"feed", "sitemap"}:
            raise ValueError("来源 %s 的 kind 不支持" % source_id)
        if source.get("kind") == "sitemap" and not source.get("include_regex"):
            raise ValueError("sitemap 来源 %s 缺少 include_regex" % source_id)


def ensure_dirs() -> None:
    for folder in (DATA_DIR, RAW_DIR, REPORT_DIR, ROOT / "日志"):
        folder.mkdir(parents=True, exist_ok=True)


def connect_db() -> sqlite3.Connection:
    connection = sqlite3.connect(str(DB_PATH))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA busy_timeout=5000")
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS items (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          source_id TEXT NOT NULL,
          external_id TEXT NOT NULL,
          source_name TEXT NOT NULL,
          source_level TEXT NOT NULL,
          track TEXT NOT NULL,
          title TEXT NOT NULL,
          url TEXT,
          published_at TEXT,
          published_ts INTEGER,
          first_seen_at TEXT NOT NULL,
          first_seen_ts INTEGER NOT NULL,
          last_seen_at TEXT NOT NULL,
          score INTEGER NOT NULL,
          reasons_json TEXT NOT NULL,
          summary TEXT,
          raw_entry TEXT NOT NULL,
          raw_hash TEXT NOT NULL,
          page_snapshot TEXT,
          UNIQUE(source_id, external_id)
        );

        CREATE INDEX IF NOT EXISTS idx_items_signal_time
          ON items(published_ts, first_seen_ts, score);

        CREATE TABLE IF NOT EXISTS source_state (
          source_id TEXT PRIMARY KEY,
          last_attempt TEXT,
          last_success TEXT,
          last_error TEXT,
          fail_count INTEGER NOT NULL DEFAULT 0,
          content_hash TEXT,
          last_snapshot TEXT,
          etag TEXT,
          last_modified TEXT
        );

        CREATE TABLE IF NOT EXISTS runs (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          started_at TEXT NOT NULL,
          finished_at TEXT,
          successful_sources INTEGER NOT NULL DEFAULT 0,
          failed_sources INTEGER NOT NULL DEFAULT 0,
          new_items INTEGER NOT NULL DEFAULT 0,
          details_json TEXT
        );
        """
    )
    return connection


def source_state(connection: sqlite3.Connection, source_id: str) -> Optional[sqlite3.Row]:
    return connection.execute("SELECT * FROM source_state WHERE source_id = ?", (source_id,)).fetchone()


def fetch_url(
    url: str,
    user_agent: str,
    timeout: int,
    etag: Optional[str] = None,
    last_modified: Optional[str] = None,
) -> Tuple[Optional[bytes], Dict[str, str]]:
    headers = {
        "User-Agent": user_agent,
        "Accept": "application/atom+xml, application/rss+xml, application/xml, text/xml, text/html;q=0.8, */*;q=0.5",
    }
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read()
            metadata = {
                "status": str(getattr(response, "status", 200)),
                "final_url": response.geturl(),
                "content_type": response.headers.get("Content-Type", ""),
                "etag": response.headers.get("ETag", ""),
                "last_modified": response.headers.get("Last-Modified", ""),
            }
            return data, metadata
    except urllib.error.HTTPError as error:
        if error.code == 304:
            return None, {
                "status": "304",
                "final_url": url,
                "content_type": "",
                "etag": etag or "",
                "last_modified": last_modified or "",
            }
        raise


def snapshot_extension(content_type: str, source_kind: str) -> str:
    lowered = content_type.lower()
    if "html" in lowered:
        return "html"
    if "json" in lowered:
        return "json"
    return "xml" if source_kind in {"feed", "sitemap"} else "bin"


def safe_fragment(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", value).strip("-")[:80] or "source"


def save_snapshot(source_id: str, data: bytes, extension: str, url: str = "") -> str:
    current = utc_now()
    day_dir = RAW_DIR / current.strftime("%Y-%m-%d")
    day_dir.mkdir(parents=True, exist_ok=True)
    url_fragment = "-" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:10] if url else ""
    filename = "%s_%s%s.%s.gz" % (
        current.strftime("%H%M%S-%f"),
        safe_fragment(source_id),
        url_fragment,
        extension,
    )
    target = day_dir / filename
    with gzip.open(str(target), "wb") as handle:
        handle.write(data)
    return str(target.relative_to(ROOT))


def term_matches(term: str, haystack: str) -> bool:
    lowered = term.casefold()
    if re.fullmatch(r"[a-z0-9][a-z0-9 ._+/-]*", lowered):
        return re.search(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(lowered), haystack) is not None
    return lowered in haystack


def score_item(title: str, summary: str, source: Dict[str, Any], scoring: Dict[str, Any]) -> Tuple[int, List[str]]:
    title_text = title.casefold()
    all_text = (title + " " + summary).casefold()
    score = int(source.get("base_score", 0))
    reasons: List[str] = []
    for group in scoring.get("groups", []):
        haystack = title_text if group.get("scope") == "title" else all_text
        matched = [term for term in group.get("terms", []) if term_matches(str(term), haystack)]
        if matched:
            score += int(group.get("weight", 0))
            reasons.append("%s：%s" % (group.get("label", "信号"), " / ".join(matched[:3])))
    negative_matches = [term for term in scoring.get("negative_terms", []) if term_matches(str(term), all_text)]
    if negative_matches:
        score -= int(scoring.get("negative_weight", 0))
        reasons.append("降权：%s" % " / ".join(negative_matches[:3]))
    return max(0, min(int(source.get("score_cap", 10)), score)), reasons


def rescore_all(connection: sqlite3.Connection, config: Dict[str, Any]) -> None:
    sources = {source["id"]: source for source in config["sources"]}
    rows = connection.execute("SELECT id, source_id, title, summary FROM items").fetchall()
    for row in rows:
        source = sources.get(row["source_id"])
        if source is None:
            continue
        score, reasons = score_item(row["title"], row["summary"] or "", source, config["scoring"])
        connection.execute(
            "UPDATE items SET score = ?, reasons_json = ? WHERE id = ?",
            (score, json.dumps(reasons, ensure_ascii=False), row["id"]),
        )
    connection.commit()


def page_metadata(
    url: str,
    source: Dict[str, Any],
    user_agent: str,
    timeout: int,
) -> Tuple[str, str, Optional[str]]:
    data, metadata = fetch_url(url, user_agent, timeout)
    if data is None:
        return "", "", None
    parser = PageMetadataParser()
    charset_match = re.search(r"charset=([A-Za-z0-9._-]+)", metadata.get("content_type", ""), re.I)
    charset = charset_match.group(1) if charset_match else "utf-8"
    parser.feed(data.decode(charset, "replace"))
    title, summary = parser.result()
    snapshot = save_snapshot(source["id"] + "-page", data, "html", url=url)
    return title, summary, snapshot


def upsert_item(
    connection: sqlite3.Connection,
    source: Dict[str, Any],
    item: Dict[str, str],
    scoring: Dict[str, Any],
    user_agent: str,
    timeout: int,
    fetch_page: bool,
) -> bool:
    external_id = item.get("external_id") or item.get("url") or ""
    existing = connection.execute(
        "SELECT id FROM items WHERE source_id = ? AND external_id = ?",
        (source["id"], external_id),
    ).fetchone()
    is_new = existing is None
    page_snapshot: Optional[str] = None

    if is_new and fetch_page and item.get("url"):
        try:
            found_title, found_summary, page_snapshot = page_metadata(
                item["url"], source, user_agent, timeout
            )
            if found_title:
                item["title"] = found_title
            if found_summary:
                item["summary"] = found_summary
        except Exception as error:
            item["summary"] = (item.get("summary", "") + " 页面元数据读取失败：" + str(error))[:12000]

    title = strip_markup(item.get("title"), 1000) or "（无标题条目）"
    summary = strip_markup(item.get("summary"), 12000)
    score, reasons = score_item(title, summary, source, scoring)
    raw_entry = item.get("raw_entry") or ""
    raw_hash = hashlib.sha256(raw_entry.encode("utf-8")).hexdigest()
    published_at = item.get("published_at") or ""
    published_ts = epoch_or_none(published_at)
    now = utc_now()
    now_iso = iso_utc(now)
    now_ts = int(now.timestamp())

    connection.execute(
        """
        INSERT INTO items (
          source_id, external_id, source_name, source_level, track, title, url,
          published_at, published_ts, first_seen_at, first_seen_ts, last_seen_at,
          score, reasons_json, summary, raw_entry, raw_hash, page_snapshot
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_id, external_id) DO UPDATE SET
          source_name = excluded.source_name,
          source_level = excluded.source_level,
          track = excluded.track,
          title = excluded.title,
          url = excluded.url,
          published_at = excluded.published_at,
          published_ts = excluded.published_ts,
          last_seen_at = excluded.last_seen_at,
          score = excluded.score,
          reasons_json = excluded.reasons_json,
          summary = excluded.summary,
          raw_entry = excluded.raw_entry,
          raw_hash = excluded.raw_hash,
          page_snapshot = COALESCE(excluded.page_snapshot, items.page_snapshot)
        """,
        (
            source["id"],
            external_id,
            source["name"],
            source["level"],
            source["track"],
            title,
            item.get("url") or "",
            published_at,
            published_ts,
            now_iso,
            now_ts,
            now_iso,
            score,
            json.dumps(reasons, ensure_ascii=False),
            summary,
            raw_entry,
            raw_hash,
            page_snapshot,
        ),
    )
    return is_new


def mark_source_success(
    connection: sqlite3.Connection,
    source_id: str,
    metadata: Dict[str, str],
    content_hash: Optional[str],
    snapshot: Optional[str],
) -> None:
    now = iso_utc()
    connection.execute(
        """
        INSERT INTO source_state (
          source_id, last_attempt, last_success, last_error, fail_count,
          content_hash, last_snapshot, etag, last_modified
        ) VALUES (?, ?, ?, NULL, 0, ?, ?, ?, ?)
        ON CONFLICT(source_id) DO UPDATE SET
          last_attempt = excluded.last_attempt,
          last_success = excluded.last_success,
          last_error = NULL,
          fail_count = 0,
          content_hash = COALESCE(excluded.content_hash, source_state.content_hash),
          last_snapshot = COALESCE(excluded.last_snapshot, source_state.last_snapshot),
          etag = CASE WHEN excluded.etag != '' THEN excluded.etag ELSE source_state.etag END,
          last_modified = CASE WHEN excluded.last_modified != '' THEN excluded.last_modified ELSE source_state.last_modified END
        """,
        (
            source_id,
            now,
            now,
            content_hash,
            snapshot,
            metadata.get("etag", ""),
            metadata.get("last_modified", ""),
        ),
    )


def mark_source_failure(connection: sqlite3.Connection, source_id: str, error: str) -> None:
    now = iso_utc()
    connection.execute(
        """
        INSERT INTO source_state (source_id, last_attempt, last_error, fail_count)
        VALUES (?, ?, ?, 1)
        ON CONFLICT(source_id) DO UPDATE SET
          last_attempt = excluded.last_attempt,
          last_error = excluded.last_error,
          fail_count = source_state.fail_count + 1
        """,
        (source_id, now, error[:2000]),
    )


def apply_freshness(
    connection: sqlite3.Connection,
    source: Dict[str, Any],
    result: Dict[str, Any],
) -> None:
    latest = connection.execute(
        "SELECT MAX(COALESCE(published_ts, first_seen_ts)) FROM items WHERE source_id = ?",
        (source["id"],),
    ).fetchone()[0]
    if not latest:
        result["freshness"] = "尚无可解析日期"
        return
    age_days = max(0.0, (utc_now().timestamp() - int(latest)) / 86400.0)
    result["freshness"] = "最近条目 %s（约 %.1f 天前）" % (
        local_time_from_epoch(int(latest)),
        age_days,
    )
    stale_after = int(source.get("stale_after_days", 0))
    if stale_after and age_days > stale_after:
        result["status"] = "陈旧"


def collect_source(
    connection: sqlite3.Connection,
    source: Dict[str, Any],
    config: Dict[str, Any],
) -> Dict[str, Any]:
    system = config["system"]
    state = source_state(connection, source["id"])
    result: Dict[str, Any] = {
        "id": source["id"],
        "name": source["name"],
        "status": "失败",
        "seen": 0,
        "new": 0,
        "error": "",
        "snapshot": "",
        "freshness": "",
    }
    try:
        data, metadata = fetch_url(
            source["url"],
            system["user_agent"],
            int(system["request_timeout_seconds"]),
            state["etag"] if state else None,
            state["last_modified"] if state else None,
        )
        if data is None:
            mark_source_success(connection, source["id"], metadata, None, None)
            result["status"] = "未变化"
            connection.commit()
            apply_freshness(connection, source, result)
            return result

        content_hash = hashlib.sha256(data).hexdigest()
        previous_hash = state["content_hash"] if state else None
        snapshot = None
        if content_hash != previous_hash:
            extension = snapshot_extension(metadata.get("content_type", ""), source["kind"])
            snapshot = save_snapshot(source["id"], data, extension, url=source["url"])
            result["snapshot"] = snapshot

        if source["kind"] == "feed":
            items = parse_feed(data, int(source.get("max_items", 50)))
        else:
            items = parse_sitemap(
                data,
                source["include_regex"],
                int(source.get("max_items", 30)),
            )

        sitemap_page_budget = 12
        for item in items:
            fetch_page = source["kind"] == "sitemap" and sitemap_page_budget > 0
            was_new = upsert_item(
                connection,
                source,
                item,
                config["scoring"],
                system["user_agent"],
                int(system["request_timeout_seconds"]),
                fetch_page,
            )
            if was_new:
                result["new"] += 1
                if fetch_page:
                    sitemap_page_budget -= 1
                    time.sleep(0.1)

        result["seen"] = len(items)
        result["status"] = "成功"
        mark_source_success(connection, source["id"], metadata, content_hash, snapshot)
        connection.commit()
        apply_freshness(connection, source, result)
        return result
    except Exception as error:
        connection.rollback()
        message = "%s: %s" % (type(error).__name__, error)
        mark_source_failure(connection, source["id"], message)
        connection.commit()
        result["error"] = message
        return result


def markdown_title(value: str) -> str:
    return value.replace("[", "\\[").replace("]", "\\]").replace("\n", " ")


def excerpt(value: str, limit: int = 320) -> str:
    text = collapse_space(value)
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def limited_rows(rows: List[sqlite3.Row], per_source: int, limit: int) -> List[sqlite3.Row]:
    counts: Dict[str, int] = {}
    selected: List[sqlite3.Row] = []
    for row in rows:
        source_id = row["source_id"]
        if counts.get(source_id, 0) >= per_source:
            continue
        selected.append(row)
        counts[source_id] = counts.get(source_id, 0) + 1
        if len(selected) >= limit:
            break
    return selected


def limited_rows_with_secondary(
    rows: List[sqlite3.Row],
    per_source: int,
    limit: int,
    secondary_minimum: int,
) -> List[sqlite3.Row]:
    selected_ids = set()
    source_counts: Dict[str, int] = {}
    secondary_count = 0
    for row in rows:
        if row["source_level"] != "L2" or secondary_count >= secondary_minimum:
            continue
        if source_counts.get(row["source_id"], 0) >= 1:
            continue
        selected_ids.add(row["id"])
        source_counts[row["source_id"]] = source_counts.get(row["source_id"], 0) + 1
        secondary_count += 1

    for row in rows:
        if len(selected_ids) >= limit:
            break
        if row["id"] in selected_ids:
            continue
        if source_counts.get(row["source_id"], 0) >= per_source:
            continue
        selected_ids.add(row["id"])
        source_counts[row["source_id"]] = source_counts.get(row["source_id"], 0) + 1

    return [row for row in rows if row["id"] in selected_ids]


def render_item(row: sqlite3.Row, grade: str) -> List[str]:
    title = markdown_title(row["title"])
    url = row["url"] or ""
    heading = "### [%s](%s)" % (title, url) if url else "### %s" % title
    reasons = json.loads(row["reasons_json"] or "[]")
    reason_text = "；".join(reasons) if reasons else "仅有来源基础分，尚无明确触发词"
    lines = [
        heading,
        "",
        "`%s · %s · %s/10` · %s · %s · %s"
        % (
            grade,
            row["source_level"],
            row["score"],
            row["source_name"],
            row["track"],
            local_time_from_epoch(row["published_ts"] or row["first_seen_ts"]),
        ),
        "",
        "**入选原因：** %s。" % reason_text,
    ]
    if row["summary"]:
        lines.extend(["", "**来源摘要：** %s" % excerpt(row["summary"])])
    lines.append("")
    return lines


def build_report(
    connection: sqlite3.Connection,
    config: Dict[str, Any],
    results: List[Dict[str, Any]],
    run_started: str,
) -> str:
    system = config["system"]
    now = utc_now()
    cutoff = int((now - dt.timedelta(days=int(system["lookback_days"]))).timestamp())
    rows = connection.execute(
        """
        SELECT * FROM items
        WHERE COALESCE(published_ts, first_seen_ts) >= ?
        ORDER BY score DESC, COALESCE(published_ts, first_seen_ts) DESC
        """,
        (cutoff,),
    ).fetchall()

    alert_threshold = int(system["alert_threshold"])
    weekly_threshold = int(system["weekly_threshold"])
    alert_rows = [row for row in rows if row["score"] >= alert_threshold]
    weekly_rows = [row for row in rows if weekly_threshold <= row["score"] < alert_threshold]
    archive_rows = [row for row in rows if row["score"] < weekly_threshold]
    run_started_dt = parse_datetime(run_started)
    run_started_ts = int(run_started_dt.timestamp()) if run_started_dt else 0
    new_alert_rows = [row for row in alert_rows if row["first_seen_ts"] >= run_started_ts]
    per_source = int(system["per_source_report_limit"])
    overall_limit = int(system["report_limit"])
    alert_limit = min(int(system.get("alert_display_limit", overall_limit)), overall_limit)
    shown_alerts = limited_rows(alert_rows, per_source, alert_limit)
    remaining_limit = max(0, overall_limit - len(shown_alerts))
    weekly_limit = min(int(system.get("weekly_display_limit", remaining_limit)), remaining_limit)
    shown_weekly = limited_rows_with_secondary(
        weekly_rows,
        per_source,
        weekly_limit,
        int(system.get("secondary_display_min", 0)),
    )

    new_count = sum(int(result["new"]) for result in results)
    successful = [result for result in results if result["status"] in {"成功", "未变化"}]
    stale = [result for result in results if result["status"] == "陈旧"]
    failed = [result for result in results if result["status"] == "失败"]
    local_now = now.astimezone()
    lines: List[str] = [
        "# AI 科技雷达｜%s" % local_now.strftime("%Y-%m-%d"),
        "",
        "> 最近刷新：%s；观察窗：最近 %s 天；本次新增 %s 条。"
        % (local_now.strftime("%Y-%m-%d %H:%M %Z"), system["lookback_days"], new_count),
        "",
        "## 先看结论",
        "",
        "- **A｜现在值得打开：%s 条**；报告展示 %s 条。" % (len(alert_rows), len(shown_alerts)),
        "- **本次新增 A：%s 条**；自动提醒只看这个数字，不重复提醒旧条目。" % len(new_alert_rows),
        "- **B｜本周值得看：%s 条**；报告展示 %s 条。" % (len(weekly_rows), len(shown_weekly)),
        "- **C｜仅归档：%s 条**；不在前台展开。" % len(archive_rows),
        "- **采集健康：%s/%s 个来源正常**；%s 个陈旧，%s 个失败。"
        % (len(successful), len(results), len(stale), len(failed)),
        "",
        "这是一份机器分流结果，不代表条目中的主张已被证实。公司公告、预印本和专业分析的证据等级不同；涉及购买、职业、政策或长期项目依赖时，请回到原文并交叉核验。",
        "",
        "## A｜现在值得打开",
        "",
    ]

    if shown_alerts:
        for row in shown_alerts:
            lines.extend(render_item(row, "A"))
    else:
        lines.extend(["本观察窗没有达到 A 级阈值的条目。没有警报也是有效结果，不需要出去补刷新闻。", ""])

    lines.extend(["## B｜本周值得看", ""])
    if shown_weekly:
        for row in shown_weekly:
            lines.extend(render_item(row, "B"))
    else:
        lines.extend(["本观察窗没有达到 B 级阈值的条目。", ""])

    reason_counts: Dict[str, int] = {}
    for row in alert_rows + weekly_rows:
        for reason in json.loads(row["reasons_json"] or "[]"):
            label = reason.split("：", 1)[0]
            if label != "降权":
                reason_counts[label] = reason_counts.get(label, 0) + 1
    lines.extend(["## 候选状态变化分布", ""])
    if reason_counts:
        for label, count in sorted(reason_counts.items(), key=lambda pair: (-pair[1], pair[0])):
            lines.append("- %s：%s 条候选证据" % (label, count))
    else:
        lines.append("- 暂无达到 B 级以上的候选状态变化。")

    lines.extend(
        [
            "",
            "这只是“哪些变量可能在动”的索引，不是趋势结论。趋势至少需要跨时间比较或多个独立来源。",
            "",
            "## 采集健康",
            "",
            "| 来源 | 状态 | 本次读取 | 本次新增 | 说明 |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for result in results:
        note = result["error"] or result.get("freshness") or (
            "内容未变化" if result["status"] == "未变化" else "正常"
        )
        lines.append(
            "| %s | %s | %s | %s | %s |"
            % (
                result["name"].replace("|", "\\|"),
                result["status"],
                result["seen"],
                result["new"],
                excerpt(note, 140).replace("|", "\\|"),
            )
        )

    lines.extend(
        [
            "",
            "## 证据位置",
            "",
            "- 结构化条目：`../数据/radar.sqlite3`",
            "- 原始快照：`../数据/raw/`（仅在响应内容变化时新增，不自动删除）",
            "- 来源与偏差说明：[来源与证据边界](../来源与证据边界.md)",
            "- 本次运行开始：`%s`" % run_started,
            "",
        ]
    )
    return "\n".join(lines)


def atomic_write(path: Path, content: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def write_report(content: str) -> Path:
    local_now = utc_now().astimezone()
    daily = REPORT_DIR / (local_now.strftime("%Y-%m-%d") + ".md")
    atomic_write(daily, content)
    atomic_write(LATEST_REPORT, content)
    return daily


def run_self_test(config: Dict[str, Any]) -> None:
    rss = b"""<?xml version='1.0'?><rss><channel><item><title>Introducing Test Model</title><link>https://example.com/a</link><guid>a</guid><pubDate>Tue, 25 Aug 2026 12:00:00 GMT</pubDate><description>New API pricing and inference benchmark.</description></item></channel></rss>"""
    atom = b"""<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'><entry><id>b</id><title>Release B</title><link href='https://example.com/b'/><updated>2026-08-25T12:00:00Z</updated><summary>Open weights.</summary></entry></feed>"""
    sitemap = b"""<?xml version='1.0'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'><url><loc>https://www.anthropic.com/news/test</loc><lastmod>2026-08-25T12:00:00Z</lastmod></url></urlset>"""
    rss_items = parse_feed(rss, 10)
    atom_items = parse_feed(atom, 10)
    sitemap_items = parse_sitemap(sitemap, r"^https://www\.anthropic\.com/news/", 10)
    assert len(rss_items) == 1 and rss_items[0]["external_id"] == "a"
    assert len(atom_items) == 1 and atom_items[0]["url"] == "https://example.com/b"
    assert len(sitemap_items) == 1
    source = {"base_score": 2}
    score, reasons = score_item(rss_items[0]["title"], rss_items[0]["summary"], source, config["scoring"])
    assert score >= int(config["system"]["alert_threshold"])
    assert reasons
    print("PASS: 配置、RSS、Atom、sitemap 与评分自检通过")


def run_collection(config: Dict[str, Any]) -> Tuple[int, Path]:
    ensure_dirs()
    connection = connect_db()
    started = iso_utc()
    cursor = connection.execute("INSERT INTO runs (started_at) VALUES (?)", (started,))
    run_id = int(cursor.lastrowid)
    connection.commit()

    enabled_sources = [source for source in config["sources"] if source.get("enabled", True)]
    results: List[Dict[str, Any]] = []
    for source in enabled_sources:
        result = collect_source(connection, source, config)
        results.append(result)
        print(
            "%-22s %-4s 读取=%-4s 新增=%-4s %s"
            % (source["name"][:22], result["status"], result["seen"], result["new"], result["error"])
        )

    rescore_all(connection, config)
    report = build_report(connection, config, results, started)
    daily_path = write_report(report)
    successful = sum(1 for result in results if result["status"] in {"成功", "未变化", "陈旧"})
    failed = sum(1 for result in results if result["status"] == "失败")
    new_items = sum(int(result["new"]) for result in results)
    connection.execute(
        """
        UPDATE runs
        SET finished_at = ?, successful_sources = ?, failed_sources = ?,
            new_items = ?, details_json = ?
        WHERE id = ?
        """,
        (
            iso_utc(),
            successful,
            failed,
            new_items,
            json.dumps(results, ensure_ascii=False),
            run_id,
        ),
    )
    connection.commit()
    connection.close()
    print("报告：%s" % daily_path)
    print("固定入口：%s" % LATEST_REPORT)
    return (0 if successful else 2), daily_path


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="收集并生成 AI 科技雷达")
    parser.add_argument("--open", action="store_true", help="生成后用默认应用打开最新报告")
    parser.add_argument("--self-test", action="store_true", help="只运行离线解析与评分自检")
    args = parser.parse_args(argv)

    config = load_config()
    if args.self_test:
        run_self_test(config)
        return 0

    exit_code, _ = run_collection(config)
    if args.open and LATEST_REPORT.exists():
        subprocess.run(["/usr/bin/open", str(LATEST_REPORT)], check=False)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
