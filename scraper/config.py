import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", str(DATA_DIR / "spotify_kworb.db"))
CACHE_TTL = int(os.getenv("SCRAPER_CACHE_TTL_SECONDS", "180"))  # 3 minutes default cache
REQUEST_TIMEOUT = int(os.getenv("SCRAPER_REQUEST_TIMEOUT_SECONDS", "15"))
USER_AGENT = os.getenv(
    "SCRAPER_USER_AGENT",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

KWORB_BASE_URL = "https://kworb.net/spotify"
SPOTIFY_PUBLIC_CHARTS_URL = "https://charts-spotify-com-service.spotify.com/public/v0/charts"
SPOTIFY_OEMBED_URL = "https://open.spotify.com/oembed"
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "AIzaSyA_lEsRmhohMgme2VSxkufK7Qk9rOZtNio")


# Country code mapping: code -> (Kworb slug, Country Name, Flag Emoji)
COUNTRIES = {
    "global": ("global", "Global", "🌐"),
    "us": ("us", "United States", "🇺🇸"),
    "gb": ("gb", "United Kingdom", "🇬🇧"),
    "uk": ("gb", "United Kingdom", "🇬🇧"),
    "de": ("de", "Germany", "🇩🇪"),
    "fr": ("fr", "France", "🇫🇷"),
    "ca": ("ca", "Canada", "🇨🇦"),
    "au": ("au", "Australia", "🇦🇺"),
    "br": ("br", "Brazil", "🇧🇷"),
    "mx": ("mx", "Mexico", "🇲🇽"),
    "es": ("es", "Spain", "🇪🇸"),
    "it": ("it", "Italy", "🇮🇹"),
    "nl": ("nl", "Netherlands", "🇳🇱"),
    "se": ("se", "Sweden", "🇸🇪"),
    "no": ("no", "Norway", "🇳🇴"),
    "dk": ("dk", "Denmark", "🇩🇰"),
    "fi": ("fi", "Finland", "🇫🇮"),
    "jp": ("jp", "Japan", "🇯🇵"),
    "kr": ("kr", "South Korea", "🇰🇷"),
    "in": ("in", "India", "🇮🇳"),
    "id": ("id", "Indonesia", "🇮🇩"),
    "ph": ("ph", "Philippines", "🇵🇭"),
    "ar": ("ar", "Argentina", "🇦🇷"),
    "co": ("co", "Colombia", "🇨🇴"),
    "cl": ("cl", "Chile", "🇨🇱"),
    "pe": ("pe", "Peru", "🇵🇪"),
    "za": ("za", "South Africa", "🇿🇦"),
    "ng": ("ng", "Nigeria", "🇳🇬"),
    "gh": ("gh", "Ghana", "🇬🇭"),
    "ke": ("ke", "Kenya", "🇰🇪"),
    "tr": ("tr", "Turkey", "🇹🇷"),
    "pl": ("pl", "Poland", "🇵🇱"),
    "ie": ("ie", "Ireland", "🇮🇪"),
    "be": ("be", "Belgium", "🇧🇪"),
    "ch": ("ch", "Switzerland", "🇨🇭"),
    "at": ("at", "Austria", "🇦🇹"),
    "pt": ("pt", "Portugal", "🇵🇹"),
    "nz": ("nz", "New Zealand", "🇳🇿"),
    "my": ("my", "Malaysia", "🇲🇾"),
    "th": ("th", "Thailand", "🇹🇭"),
    "sg": ("sg", "Singapore", "🇸🇬"),
    "vn": ("vn", "Vietnam", "🇻🇳"),
}

