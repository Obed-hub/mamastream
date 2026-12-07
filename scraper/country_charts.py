import time
import requests
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from typing import Dict, List, Any, Tuple

COUNTRY_MATRIX_LIST: List[Tuple[str, str, str]] = [
    ("global", "Global", "🌐"),
    ("ng", "Nigeria", "🇳🇬"),
    ("za", "South Africa", "🇿🇦"),
    ("gh", "Ghana", "🇬🇭"),
    ("ke", "Kenya", "🇰🇪"),
    ("us", "United States", "🇺🇸"),
    ("gb", "United Kingdom", "🇬🇧"),
    ("ca", "Canada", "🇨🇦"),
    ("fr", "France", "🇫🇷"),
    ("de", "Germany", "🇩🇪"),
    ("br", "Brazil", "🇧🇷"),
    ("in", "India", "🇮🇳"),
    ("jp", "Japan", "🇯🇵"),
    ("au", "Australia", "🇦🇺"),
]

_COUNTRY_MAP = {cc: (name, flag) for cc, name, flag in COUNTRY_MATRIX_LIST}
_CHARTS_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_MATRIX_CACHE: Tuple[float, List[Dict[str, Any]]] = (0.0, [])
_CACHE_TTL = 900  # 15 minutes
_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0"}


class _FirstTableParser(HTMLParser):
    """Lightweight stdlib HTML parser extracting the first table's rows."""

    def __init__(self) -> None:
        super().__init__()
        self.in_table = False
        self.done_table = False
        self.in_tr = False
        self.in_cell = False
        self.rows: List[List[str]] = []
        self.cur_row: List[str] = []
        self.cur_cell: List[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "table" and not self.done_table and not self.in_table:
            self.in_table = True
        elif self.in_table and tag == "tr":
            self.in_tr = True
            self.cur_row = []
        elif self.in_tr and tag in ("td", "th"):
            self.in_cell = True
            self.cur_cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "table" and self.in_table:
            self.in_table = False
            self.done_table = True
        elif tag == "tr" and self.in_tr:
            self.in_tr = False
            if self.cur_row:
                self.rows.append(self.cur_row)
        elif tag in ("td", "th") and self.in_cell:
            self.in_cell = False
            self.cur_row.append(" ".join("".join(self.cur_cell).split()))

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self.cur_cell.append(data)


def _fetch_rows(url: str) -> List[List[str]]:
    try:
        resp = requests.get(url, timeout=8, headers=_HEADERS)
        if resp.status_code != 200:
            return []
        resp.encoding = "utf-8"
        parser = _FirstTableParser()
        parser.feed(resp.text)
        return parser.rows
    except Exception:
        return []


def _split_artist_title(raw: str) -> Tuple[str, str]:
    if " - " in raw:
        artist, title = raw.split(" - ", 1)
        return artist.strip(), title.strip()
    return "", raw.strip()


def _parse_spotify(rows: List[List[str]], limit: int) -> List[Dict[str, Any]]:
    out = []
    for row in rows[1:]:
        if len(row) < 7 or not row[0].isdigit():
            continue
        artist, title = _split_artist_title(row[2])
        out.append({
            "pos": int(row[0]),
            "move": row[1],
            "artist": artist,
            "title": title,
            "days": row[3],
            "peak": row[4],
            "streams": row[6],
            "daily_diff": row[7] if len(row) > 7 else "",
        })
        if len(out) >= limit:
            break
    return out


def _parse_simple_rank(rows: List[List[str]], limit: int) -> List[Dict[str, Any]]:
    """Parses Kworb Apple Music & Shazam country tables: [pos, move, 'Artist - Title']."""
    out = []
    for row in rows:
        if len(row) < 3 or not row[0].isdigit():
            continue
        artist, title = _split_artist_title(row[2])
        out.append({
            "pos": int(row[0]),
            "move": row[1],
            "artist": artist,
            "title": title,
        })
        if len(out) >= limit:
            break
    return out


def _parse_apple_global(rows: List[List[str]], limit: int) -> List[Dict[str, Any]]:
    """Parses Kworb Worldwide Apple Music Songs table."""
    out = []
    for row in rows[1:]:
        if len(row) < 3 or not row[0].isdigit():
            continue
        artist, title = _split_artist_title(row[2])
        out.append({
            "pos": int(row[0]),
            "move": row[1],
            "artist": artist,
            "title": title,
            "days": row[3] if len(row) > 3 else "",
            "peak": row[4] if len(row) > 4 else "",
            "points": row[5] if len(row) > 5 else "",
        })
        if len(out) >= limit:
            break
    return out


def _parse_youtube(rows: List[List[str]], limit: int) -> List[Dict[str, Any]]:
    """Parses Kworb YouTube insights table."""
    out = []
    for row in rows[1:]:
        if len(row) < 3 or not row[0].isdigit():
            continue
        artist, title = _split_artist_title(row[2])
        out.append({
            "pos": int(row[0]),
            "move": row[1],
            "artist": artist,
            "title": title,
            "weeks": row[3] if len(row) > 3 else "",
            "peak": row[4] if len(row) > 4 else "",
            "streams": row[6] if len(row) > 6 else "",
            "daily_diff": row[7] if len(row) > 7 else "",
        })
        if len(out) >= limit:
            break
    return out


def get_country_charts(country: str = "ng", limit: int = 50) -> Dict[str, Any]:
    cc = (country or "ng").lower().strip()
    if cc == "uk":
        cc = "gb"
    now = time.time()
    cached = _CHARTS_CACHE.get(cc)
    if cached and (now - cached[0]) < _CACHE_TTL:
        data = cached[1]
        return {
            **data,
            "spotify": data["spotify"][:limit],
            "apple_music": data["apple_music"][:limit],
            "shazam": data["shazam"][:limit],
            "youtube": data["youtube"][:limit],
        }

    name, flag = _COUNTRY_MAP.get(cc, (cc.upper(), "🌍"))
    if cc == "global":
        urls = {
            "spotify": "https://kworb.net/spotify/country/global_daily.html",
            "apple_music": "https://kworb.net/apple_songs/index.html",
            "shazam": "",
            "youtube": "https://kworb.net/youtube/trending_music.html",
        }
    else:
        urls = {
            "spotify": f"https://kworb.net/spotify/country/{cc}_daily.html",
            "apple_music": f"https://kworb.net/charts/apple_s/{cc}.html",
            "shazam": f"https://kworb.net/charts/shazam/{cc}.html",
            "youtube": f"https://kworb.net/youtube/insights/{cc}.html",
        }

    with ThreadPoolExecutor(max_workers=4) as ex:
        f_sp = ex.submit(_fetch_rows, urls["spotify"]) if urls["spotify"] else None
        f_am = ex.submit(_fetch_rows, urls["apple_music"]) if urls["apple_music"] else None
        f_sh = ex.submit(_fetch_rows, urls["shazam"]) if urls["shazam"] else None
        f_yt = ex.submit(_fetch_rows, urls["youtube"]) if urls["youtube"] else None

        sp_rows = f_sp.result() if f_sp else []
        am_rows = f_am.result() if f_am else []
        sh_rows = f_sh.result() if f_sh else []
        yt_rows = f_yt.result() if f_yt else []

    max_store = max(limit, 50)
    result = {
        "country": cc,
        "name": name,
        "flag": flag,
        "spotify": _parse_spotify(sp_rows, max_store),
        "apple_music": _parse_apple_global(am_rows, max_store) if cc == "global" else _parse_simple_rank(am_rows, max_store),
        "shazam": _parse_simple_rank(sh_rows, max_store),
        "youtube": _parse_youtube(yt_rows, max_store),
    }
    _CHARTS_CACHE[cc] = (now, result)
    return {
        **result,
        "spotify": result["spotify"][:limit],
        "apple_music": result["apple_music"][:limit],
        "shazam": result["shazam"][:limit],
        "youtube": result["youtube"][:limit],
    }


def get_country_matrix() -> List[Dict[str, Any]]:
    """Returns the #1 song across Spotify, Apple Music, Shazam, and YouTube for all matrix countries."""
    global _MATRIX_CACHE
    now = time.time()
    if _MATRIX_CACHE[1] and (now - _MATRIX_CACHE[0]) < _CACHE_TTL:
        return _MATRIX_CACHE[1]

    def _one(item: Tuple[str, str, str]) -> Dict[str, Any]:
        cc, name, flag = item
        data = get_country_charts(cc, limit=5)

        def top1(arr: List[Dict[str, Any]]) -> str:
            if not arr:
                return "—"
            t = arr[0]
            return f"{t['artist']} - {t['title']}" if t.get("artist") else t.get("title", "—")

        return {
            "country": cc,
            "name": name,
            "flag": flag,
            "spotify_1": top1(data["spotify"]),
            "apple_1": top1(data["apple_music"]),
            "shazam_1": top1(data["shazam"]),
            "youtube_1": top1(data["youtube"]),
        }

    with ThreadPoolExecutor(max_workers=8) as ex:
        rows = list(ex.map(_one, COUNTRY_MATRIX_LIST))

    _MATRIX_CACHE = (now, rows)
    return rows
