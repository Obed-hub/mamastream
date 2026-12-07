import re
import time
import urllib.request
from typing import Dict, List, Optional, Tuple, Any
from html.parser import HTMLParser
from scraper.config import USER_AGENT, REQUEST_TIMEOUT, CACHE_TTL

# In-memory cache: url -> (timestamp, data)
_CACHE: Dict[str, Tuple[float, Any]] = {}

def get_from_cache(key: str) -> Optional[Any]:
    if key in _CACHE:
        ts, data = _CACHE[key]
        if time.time() - ts < CACHE_TTL:
            return data
    return None

def set_in_cache(key: str, data: Any):
    _CACHE[key] = (time.time(), data)

def clean_int(val: Any) -> int:
    """Cleans strings like '5,099,925', '+78,221', '-49,205', '(x18)', '--' to int."""
    if val is None:
        return 0
    if isinstance(val, (int, float)):
        return int(val)
    s = str(val).strip().replace(",", "").replace("+", "")
    # Check for empty or dashes
    if not s or s == "--" or s == "=":
        return 0
    # Strip any brackets
    s = re.sub(r"[()x]", "", s)
    try:
        return int(float(s))
    except ValueError:
        return 0

def format_compact_number(val: int) -> str:
    """Formats 123456789 into 123.5M or 1.2B"""
    if abs(val) >= 1_000_000_000:
        return f"{val / 1_000_000_000:.2f}B"
    if abs(val) >= 1_000_000:
        return f"{val / 1_000_000:.2f}M"
    if abs(val) >= 1_000:
        return f"{val / 1_000:.1f}K"
    return str(val)


def clean_millions_to_int(val: Any) -> int:
    """Kworb artists table lists streams in Millions (e.g. '144,222.8' -> 144,222,800,000, '59.836' -> 59,836,000)."""
    if val is None:
        return 0
    if isinstance(val, (int, float)):
        return int(val)
    s = str(val).strip().replace(",", "")
    if not s or s == "--" or s == "=":
        return 0
    try:
        f = float(s)
        return int(f * 1_000_000)
    except ValueError:
        return 0

def format_compact_number(val: int) -> str:
    """Formats 123456789 into 123.5M or 1.2B"""
    if abs(val) >= 1_000_000_000:
        return f"{val / 1_000_000_000:.2f}B"
    if abs(val) >= 1_000_000:
        return f"{val / 1_000_000:.2f}M"
    if abs(val) >= 1_000:
        return f"{val / 1_000:.1f}K"
    return str(val)



def extract_spotify_id(href_or_uri: str) -> Optional[str]:
    """
    Extracts 22-char Spotify alphanumeric ID from:
    - '../artist/45dkTj5sMRSjrmBSBeiHym.html'
    - '../track/2sFepQNyl1WjpROruP8bJ0.html'
    - 'spotify:track:2sFepQNyl1WjpROruP8bJ0'
    - 'https://open.spotify.com/track/2sFepQNyl1WjpROruP8bJ0'
    """
    if not href_or_uri:
        return None
    m = re.search(r"([0-9A-Za-z]{22})", href_or_uri)
    if m:
        return m.group(1)
    return None

class KworbTableParser(HTMLParser):
    """
    Lightweight, fast HTML table parser that captures:
    - Plain text per cell
    - All hyperlinks (<a href="...">) inside each cell
    - Table headers and row data
    """
    def __init__(self):
        super().__init__()
        self.in_table = False
        self.in_tr = False
        self.in_cell = False
        self.current_row: List[Dict[str, Any]] = []
        self.current_cell: Dict[str, Any] = {"text": "", "links": [], "link_texts": []}
        self.rows: List[List[Dict[str, Any]]] = []
        self.tables: List[List[List[Dict[str, Any]]]] = []
        self._current_a_text = ""
        self._current_a_href = None

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        if tag == "table":
            self.in_table = True
            self.rows = []
        elif tag == "tr" and self.in_table:
            self.in_tr = True
            self.current_row = []
        elif tag in ("td", "th") and self.in_tr:
            self.in_cell = True
            self.current_cell = {"text": "", "links": [], "link_texts": [], "tag": tag, "class": attrs_dict.get("class", "")}
        elif tag == "a" and self.in_cell:
            self._current_a_href = attrs_dict.get("href", "")
            self._current_a_text = ""

    def handle_endtag(self, tag):
        if tag == "a" and self.in_cell:
            if self._current_a_href:
                self.current_cell["links"].append(self._current_a_href)
                self.current_cell["link_texts"].append(self._current_a_text.strip())
            self._current_a_href = None
            self._current_a_text = ""
        elif tag in ("td", "th") and self.in_cell:
            self.in_cell = False
            self.current_cell["text"] = self.current_cell["text"].strip()
            self.current_row.append(self.current_cell)
        elif tag == "tr" and self.in_tr:
            self.in_tr = False
            if self.current_row:
                self.rows.append(self.current_row)
        elif tag == "table" and self.in_table:
            self.in_table = False
            if self.rows:
                self.tables.append(self.rows)

    def handle_data(self, data):
        if self.in_cell:
            self.current_cell["text"] += data
            if self._current_a_href is not None:
                self._current_a_text += data

def fetch_html(url: str, use_cache: bool = True, retries: int = 3) -> str:
    """Fetches HTML with caching, headers, and exponential-backoff retries."""
    if use_cache:
        cached = get_from_cache(url)
        if cached is not None:
            return cached

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    last_exc: Exception = RuntimeError("fetch_html: no attempts made")
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
            if use_cache:
                set_in_cache(url, html)
            return html
        except Exception as exc:
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(2 ** attempt)   # 1 s, 2 s before 2nd and 3rd try

    raise last_exc
