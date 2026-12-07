import time
import requests
from typing import Dict, List, Any, Tuple
from scraper.country_charts import _FirstTableParser, _split_artist_title

_CACHE: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}
_CACHE_TTL = 1800  # 30 minutes
_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0"}

PERIOD_MAP: Dict[str, Tuple[str, str]] = {
    "all": ("https://kworb.net/spotify/songs.html", "All-Time Most Streamed"),
    "2025": ("https://kworb.net/spotify/songs_2025.html", "2025 Top Songs"),
    "2024": ("https://kworb.net/spotify/songs_2024.html", "2024 Top Songs"),
    "2023": ("https://kworb.net/spotify/songs_2023.html", "2023 Top Songs"),
    "2022": ("https://kworb.net/spotify/songs_2022.html", "2022 Top Songs"),
    "2021": ("https://kworb.net/spotify/songs_2021.html", "2021 Top Songs"),
    "2020": ("https://kworb.net/spotify/songs_2020.html", "2020 Top Songs"),
    "2019": ("https://kworb.net/spotify/songs_2019.html", "2019 Top Songs"),
    "2018": ("https://kworb.net/spotify/songs_2018.html", "2018 Top Songs"),
    "2017": ("https://kworb.net/spotify/songs_2017.html", "2017 Top Songs"),
    "2016": ("https://kworb.net/spotify/songs_2016.html", "2016 Top Songs"),
    "2015": ("https://kworb.net/spotify/songs_2015.html", "2015 Top Songs"),
    "2014": ("https://kworb.net/spotify/songs_2014.html", "2014 Top Songs"),
    "2013": ("https://kworb.net/spotify/songs_2013.html", "2013 Top Songs"),
    "2012": ("https://kworb.net/spotify/songs_2012.html", "2012 Top Songs"),
    "2011": ("https://kworb.net/spotify/songs_2011.html", "2011 Top Songs"),
    "2010": ("https://kworb.net/spotify/songs_2010.html", "2010 Top Songs"),
    "2005": ("https://kworb.net/spotify/songs_2005.html", "2005–2009 Hits"),
    "2000": ("https://kworb.net/spotify/songs_2000.html", "2000–2004 Hits"),
    "1990": ("https://kworb.net/spotify/songs_1990.html", "1990s Classics"),
    "1980": ("https://kworb.net/spotify/songs_1980.html", "1980s Classics"),
    "1970": ("https://kworb.net/spotify/songs_1970.html", "1970s Classics"),
}


def get_songs_by_year(period: str = "2024", q: str = "", limit: int = 100) -> Dict[str, Any]:
    key = (period or "2024").lower().strip()
    if key not in PERIOD_MAP:
        key = "2024"
    url, label = PERIOD_MAP[key]

    now = time.time()
    cached = _CACHE.get(key)
    if cached and (now - cached[0]) < _CACHE_TTL:
        items = cached[1]
    else:
        resp = requests.get(url, timeout=10, headers=_HEADERS)
        if resp.status_code != 200:
            return {"period": key, "label": label, "total": 0, "items": []}
        resp.encoding = "utf-8"
        parser = _FirstTableParser()
        parser.feed(resp.text)
        items = []
        for idx, row in enumerate(parser.rows[1:], 1):
            if len(row) < 3:
                continue
            artist, title = _split_artist_title(row[0])
            items.append({
                "rank": idx,
                "artist": artist,
                "title": title,
                "streams": row[1],
                "daily": row[2],
            })
        _CACHE[key] = (now, items)

    query = (q or "").strip().lower()
    if query:
        filtered = [
            it for it in items
            if query in it["title"].lower() or query in it["artist"].lower()
        ]
    else:
        filtered = items

    return {
        "period": key,
        "label": label,
        "total": len(filtered),
        "items": filtered[:limit],
    }
