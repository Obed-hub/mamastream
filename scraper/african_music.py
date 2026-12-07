"""
African Music & Streaming Milestones Engine.
Tracks stream tallies, historical firsts (e.g. first to 100M, first to 1B),
and catalog metrics for African superstars on Spotify with real Spotify API images.
"""

from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from scraper.kworb_scraper import KworbScraper
from scraper.spotify_scraper import SpotifyScraper
from scraper.storage import StorageEngine

# Curated catalog of prominent artists on Spotify (African icons + global titans)
ARTISTS_CATALOG = [
    # --- African Superstars ---
    {"name": "Burna Boy", "id": "3wcj11K77LjEY1PkEazffa", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afro-Fusion", "type": "artist"},
    {"name": "Wizkid", "id": "3tVQdUvClmAT7URs9V3rsp", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afrobeats", "type": "artist"},
    {"name": "Rema", "id": "46pWGuE3dSwY3bMMXGBvVS", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afrorave / Afrobeats", "type": "artist"},
    {"name": "Asake", "id": "3a1tBryiczPAZpgoZN9Rzg", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afrobeats / Amapiano", "type": "artist"},
    {"name": "Davido", "id": "0Y3agQaa6g2r0YmHPOO9rh", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afrobeats", "type": "artist"},
    {"name": "Tyla", "id": "3SozjO3Lat463tQICI9LcE", "country": "South Africa", "flag": "🇿🇦", "genre": "Amapiano / Pop", "type": "artist"},
    {"name": "Omah Lay", "id": "5yOvAmpIR7hVxiS6Ls5DPO", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afro-Depression", "type": "artist"},
    {"name": "Fireboy DML", "id": "75VKfyoBlkmrJFDqo1o2VY", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afro-Life", "type": "artist"},
    {"name": "Kizz Daniel", "id": "1X6cBGnXpEpN7CmflLKmLV", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afropop", "type": "artist"},
    {"name": "Seyi Vibez", "id": "4zmZ8lVLzGc84S4v2B1rLx", "country": "Nigeria", "flag": "🇳🇬", "genre": "Street-Hop", "type": "artist"},
    {"name": "Tems", "id": "687cZJR45JO7jhk1LHIbgq", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afrobeats / R&B", "type": "artist"},
    {"name": "CKay", "id": "048LktY5zMnakWq7PTtFrz", "country": "Nigeria", "flag": "🇳🇬", "genre": "Emo-Afrobeats", "type": "artist"},
    {"name": "Ayra Starr", "id": "3ZpEKRjHaHANcpk10u6Ntq", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afropop", "type": "artist"},
    {"name": "Shallipopi", "id": "4TKhxSkqClXrdtUWgKqHVU", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afro-Pluto", "type": "artist"},
    {"name": "Olamide", "id": "4ovtyvs7j1jSmwhkBGHqSr", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afro-Rap", "type": "artist"},
    {"name": "Tiwa Savage", "id": "1hNaHKp2Za5YdOAG0WnRbc", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afrobeats", "type": "artist"},
    {"name": "Ruger", "id": "0a1SidMjD8D6EHvJph4n2H", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afrodancehall", "type": "artist"},
    {"name": "Black Sherif", "id": "2LiqbH7OhqP0yuaG8VL1wJ", "country": "Ghana", "flag": "🇬🇭", "genre": "Highlife / Drill", "type": "artist"},
    {"name": "Bella Shmurda", "id": "7kK5badbqOjd8WlT2XWMeM", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afro-Conscious", "type": "artist"},
    {"name": "Young Jonn", "id": "4JM1zsVj1pt38Q8mhv5teI", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afropop", "type": "artist"},
    {"name": "Odumodublvck", "id": "3LOm0AZjpwVQebvkyanjDy", "country": "Nigeria", "flag": "🇳🇬", "genre": "Okporoko Drill", "type": "artist"},
    {"name": "Diamond Platnumz", "id": "3cAisWS37sGCCtRgWfvrod", "country": "Tanzania", "flag": "🇹🇿", "genre": "Bongo Flava", "type": "artist"},

    # --- More Nigerian Stars (Kworb-Verified) ---
    # BNXN fka Buju — 2.2B+ Spotify streams, one of Nigeria's fastest-rising acts
    {"name": "BNXN", "id": "3zaDigUwjHvjOkSn0NDf9x", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afropop / Street-pop", "type": "artist"},
    # Mr Eazi — Pioneer of Banku Music, 1.6B+ streams, UK/African crossover
    {"name": "Mr Eazi", "id": "4TAoP0f9OuWZUesao43xUW", "country": "Nigeria", "flag": "🇳🇬", "genre": "Banku Music / Afropop", "type": "artist"},
    # Joeboy — 700M+ Spotify streams, Afropop hitmaker
    {"name": "Joeboy", "id": "1XavfPKBpNjkOfxHINlMHF", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afropop / R&B", "type": "artist"},
    # Victony — Alt-Afrobeats pioneer, 1.6B+ streams, massively viral 2023-2024
    {"name": "Victony", "id": "1E5hfn5BduN2nnoZCJmUVG", "country": "Nigeria", "flag": "🇳🇬", "genre": "Afropop / Alt-Afrobeats", "type": "artist"},

    # --- Global Streaming Titans ---
    {"name": "Drake", "id": "3TVXtAsR1Inumwj472S9r4", "country": "Canada", "flag": "🇨🇦", "genre": "Hip-Hop / Rap", "type": "artist"},
    {"name": "Taylor Swift", "id": "06HL4z0CvFAxyc27GXpf02", "country": "United States", "flag": "🇺🇸", "genre": "Pop / Country", "type": "artist"},
    {"name": "The Weeknd", "id": "1Xyo4u8uXC1ZmMpatF05PJ", "country": "Canada", "flag": "🇨🇦", "genre": "R&B / Pop", "type": "artist"},
    {"name": "Bad Bunny", "id": "4q3ewBCX7sLwd24euuV69X", "country": "Puerto Rico", "flag": "🇵🇷", "genre": "Reggaeton / Latin", "type": "artist"},
    {"name": "Justin Bieber", "id": "1uNFoZAHBGtllmzznpCI3s", "country": "Canada", "flag": "🇨🇦", "genre": "Pop", "type": "artist"},
    {"name": "Ariana Grande", "id": "66CXWjxzNUsdJxJ2JdwvnR", "country": "United States", "flag": "🇺🇸", "genre": "Pop / R&B", "type": "artist"},
    {"name": "Ed Sheeran", "id": "6eUKZXaKkcviH0Ku9w2n3V", "country": "United Kingdom", "flag": "🇬🇧", "genre": "Pop", "type": "artist"},
    {"name": "Travis Scott", "id": "0Y5tJX1MQlPlqiwlOH1tJY", "country": "United States", "flag": "🇺🇸", "genre": "Trap / Hip-Hop", "type": "artist"},
    {"name": "Eminem", "id": "7dGJo4pcD2V6oG8kP0tJRR", "country": "United States", "flag": "🇺🇸", "genre": "Hip-Hop", "type": "artist"},
    {"name": "Kanye West", "id": "5K4W6rqBFWDnAN6FQUkS6x", "country": "United States", "flag": "🇺🇸", "genre": "Hip-Hop", "type": "artist"},
    {"name": "Billie Eilish", "id": "6qqNVTkY8uBg9cP3Jd7DAH", "country": "United States", "flag": "🇺🇸", "genre": "Alt-Pop", "type": "artist"},
    {"name": "Post Malone", "id": "246dkjvS1zLTtiykYqq8Gv", "country": "United States", "flag": "🇺🇸", "genre": "Hip-Hop / Pop", "type": "artist"},
    {"name": "Rihanna", "id": "5pKCCKE222ZGEQo2Z5flik", "country": "Barbados", "flag": "🇧🇧", "genre": "R&B / Pop", "type": "artist"},
    {"name": "Kendrick Lamar", "id": "2YZyLoL8N0Wb9xBt1NhZWg", "country": "United States", "flag": "🇺🇸", "genre": "Hip-Hop", "type": "artist"},
    {"name": "SZA", "id": "7tYKF4w9nC0nq9CsPZTHte", "country": "United States", "flag": "🇺🇸", "genre": "R&B / Neo-Soul", "type": "artist"},
    {"name": "Bruno Mars", "id": "0du5cEVh5yTK9QJze8zA0C", "country": "United States", "flag": "🇺🇸", "genre": "Funk / Pop", "type": "artist"},
    {"name": "Coldplay", "id": "4gzpq5YvW9G6TcefvBPZki", "country": "United Kingdom", "flag": "🇬🇧", "genre": "Alt-Rock / Pop", "type": "artist"},
    {"name": "Imagine Dragons", "id": "53XhwfbYqKCa1cC15pYq2q", "country": "United States", "flag": "🇺🇸", "genre": "Pop Rock", "type": "artist"},
    {"name": "NF", "id": "6fOMl44jA4Sp5b9PpYCkzz", "country": "United States", "flag": "🇺🇸", "genre": "Hip-Hop", "type": "artist"},
]

# Verified Historical Milestones Data
HISTORICAL_MILESTONES = [
    {
        "milestone": "First African Artist on a Song to Reach 100M & 1B Streams",
        "artist": "Wizkid",
        "track": "One Dance (Drake feat. Wizkid & Kyla)",
        "year": "2016",
        "details": "In 2016, Wizkid made history on Drake's 'One Dance'. It wasn't just the first song featuring an African artist to pass 100 million streams—it became the first song in entire Spotify history to surpass 1 Billion streams in October 2016. Today it stands at over 4.55 Billion streams.",
        "category": "All-Time Historic First",
        "badge": "1B First in Spotify History"
    },
    {
        "milestone": "First Solo African Lead Artist Track to Reach 100 Million Streams",
        "artist": "Burna Boy",
        "track": "On The Low",
        "year": "2020",
        "details": "Released in late 2018 on the acclaimed 'African Giant' album, Burna Boy's 'On The Low' became one of the earliest solo-lead Afrobeats songs without a Western pop feature to organically cross 100 Million streams in 2020. Currently stands at over 440 Million streams.",
        "category": "Solo Lead 100M",
        "badge": "First Solo 100M Track"
    },
    {
        "milestone": "First African Artist with 3 Albums Over 100 Million Streams",
        "artist": "Burna Boy",
        "track": "African Giant, Outside, Twice as Tall",
        "year": "2021",
        "details": "In May 2021, Burna Boy officially became the first African musician to have three separate studio albums surpass 100 million streams each on Spotify.",
        "category": "Album Streaming Milestone",
        "badge": "3x 100M Albums"
    },
    {
        "milestone": "Fastest African Solo Song to 100M & First to Reach 1 Billion Streams",
        "artist": "CKay",
        "track": "love nwantiti (ah ah ah)",
        "year": "2021",
        "details": "CKay's 'love nwantiti' went viral globally in late 2021, breaking speed records to 100 Million and 500 Million streams, before becoming the very first song by an African lead artist to join Spotify's Billions Club (now over 1.08 Billion on the original and 745M on remixes).",
        "category": "Solo 1 Billion Milestone",
        "badge": "First Solo Lead 1 Billion"
    },
    {
        "milestone": "Most Streamed African Song in History (>2 Billion Streams)",
        "artist": "Rema",
        "track": "Calm Down (with Selena Gomez)",
        "year": "2022 - 2023",
        "details": "Rema's 'Calm Down' is the undisputed highest-streamed African song of all time. The remix with Selena Gomez has reached nearly 2 Billion streams (1.984B) with the solo version adding another 764M, for a combined total over 2.74 Billion streams.",
        "category": "All-Time Record",
        "badge": "Highest Streamed African Song"
    },
    {
        "milestone": "First South African Solo Artist to Surpass 1 Billion Streams",
        "artist": "Tyla",
        "track": "Water",
        "year": "2023 - 2024",
        "details": "Tyla's global breakout smash 'Water' won a Grammy Award and became the fastest song by a female South African artist to pass 100M, 500M, and 1 Billion streams (currently at 1.502 Billion streams).",
        "category": "Amapiano / South Africa First",
        "badge": "First SA Solo 1 Billion"
    },
    {
        "milestone": "First African Artist to Surpass 10 Billion Total Spotify Streams",
        "artist": "Wizkid & Burna Boy",
        "track": "Entire Catalogs",
        "year": "2023 - 2024",
        "details": "Wizkid crossed 10 Billion streams across all credits first (currently at 11.8 Billion), followed by Burna Boy (currently at 11.2 Billion), cementing them as the two biggest African streaming giants in global history.",
        "category": "Career Catalog Milestone",
        "badge": "10 Billion Club"
    }
]

# Cache for real Spotify artist images so we don't repeat API calls
_SPOTIFY_IMAGE_CACHE: Dict[str, str] = {}

class AfricanMusicEngine:
    def __init__(self, kworb: Optional[KworbScraper] = None, spotify: Optional[SpotifyScraper] = None, storage: Optional[Any] = None):
        self.kworb = kworb or KworbScraper()
        self.spotify = spotify or SpotifyScraper()
        self.storage = storage or StorageEngine()
        # Pre-seed DB if needed
        self.seed_artists_database()

    def get_milestones_info(self) -> List[Dict[str, Any]]:
        """Returns the curated verified historical milestones list."""
        return HISTORICAL_MILESTONES

    def get_artist_real_image(self, artist_id: str, artist_name: str) -> Optional[str]:
        """
        Fetches and caches the official high-resolution image.
        Checks in-memory cache and SQLite database first to avoid external API calls.
        """
        # 1. Check in-memory cache
        if artist_id in _SPOTIFY_IMAGE_CACHE:
            return _SPOTIFY_IMAGE_CACHE[artist_id]

        # 2. Check SQLite database (zero network requests)
        try:
            db_artist = self.storage.get_artist_by_id(artist_id)
            if db_artist and db_artist.get("image_url"):
                img = db_artist["image_url"]
                _SPOTIFY_IMAGE_CACHE[artist_id] = img
                return img
        except Exception:
            pass

        # 3. Fallback to Spotify Web API credentials
        img = None
        if self.spotify.has_api_credentials():
            profile = self.spotify.get_artist(artist_id)
            if profile and profile.get("image_url"):
                img = profile["image_url"]
            else:
                search_res = self.spotify.search(artist_name, search_type="artist", limit=1)
                if search_res.get("artists") and search_res["artists"][0].get("image_url"):
                    img = search_res["artists"][0]["image_url"]

        # 4. Fallback to oEmbed thumbnail
        if not img:
            oembed = self.spotify.get_oembed(f"https://open.spotify.com/artist/{artist_id}")
            img = oembed.get("thumbnail_url")

        # 5. Save permanently in SQLite DB so we never fetch from Spotify API again
        if img:
            _SPOTIFY_IMAGE_CACHE[artist_id] = img
            try:
                self.storage.upsert_artist({
                    "id": artist_id,
                    "name": artist_name,
                    "image_url": img
                })
            except Exception:
                pass
            return img

        return None

    AFRICAN_COUNTRIES = {
        "Nigeria", "South Africa", "Ghana", "Tanzania", "Kenya",
        "Uganda", "Congo", "DR Congo", "Senegal", "Cameroon", "Ivory Coast", "Benin"
    }

    def seed_artists_database(self):
        """Populates the SQLite database with all catalog artists, real images, and cached stats."""
        from scraper.config import BASE_DIR
        import json
        grid_cache_file = BASE_DIR / "data" / "spotify_grid_cache.json"

        # If cache file exists, import all into SQLite
        if grid_cache_file.exists():
            try:
                with open(grid_cache_file, "r", encoding="utf-8") as f:
                    cached = json.load(f)
                    for item in cached.get("data", []):
                        if not item.get("id"):
                            continue
                        is_african = item.get("country") in self.AFRICAN_COUNTRIES or "afro" in str(item.get("genre", "")).lower()
                        self.storage.upsert_artist({
                            "id": item["id"],
                            "name": item["name"],
                            "country": item.get("country"),
                            "flag": item.get("flag"),
                            "genre": item.get("genre"),
                            "image_url": item.get("image_url"),
                            "total_streams": item.get("total_streams", 0),
                            "daily_streams": item.get("daily_streams", 0),
                            "tracks_over_100m": item.get("songs_over_100m", 0),
                            "is_african": is_african,
                            "spotify_url": item.get("spotify_url", f"https://open.spotify.com/artist/{item['id']}")
                        })
                        if item.get("image_url"):
                            _SPOTIFY_IMAGE_CACHE[item["id"]] = item["image_url"]
            except Exception:
                pass

        # Also seed any missing base catalog items into SQLite
        for a in ARTISTS_CATALOG:
            try:
                existing = self.storage.get_artist_by_id(a["id"])
                if not existing:
                    is_african = a["country"] in self.AFRICAN_COUNTRIES
                    self.storage.upsert_artist({
                        "id": a["id"],
                        "name": a["name"],
                        "country": a["country"],
                        "flag": a["flag"],
                        "genre": a["genre"],
                        "is_african": is_african,
                        "spotify_url": f"https://open.spotify.com/artist/{a['id']}"
                    })
            except Exception:
                pass

    def _fetch_single_grid_item(self, a: Dict[str, Any]) -> Dict[str, Any]:
        """Helper to fetch a single artist's grid stats safely."""
        real_image = self.get_artist_real_image(a["id"], a["name"])
        total_streams = 0
        daily_streams = 0
        songs_100m_count = 0
        top_track_title = None

        try:
            disco = self.kworb.get_artist_discography(a["id"], use_cache=True)
            total_streams = disco.summary.get("Streams", {}).get("total", 0)
            daily_streams = disco.summary.get("Daily", {}).get("total", 0)
            songs_100m = [s for s in disco.songs if s.total_streams >= 100_000_000]
            songs_100m_count = len(songs_100m)
            if disco.songs:
                top_track_title = disco.songs[0].title
        except Exception:
            pass

        return {
            "id": a["id"],
            "name": a["name"],
            "type": "artist",
            "subtitle": "Artist",
            "country": a["country"],
            "flag": a["flag"],
            "genre": a["genre"],
            "image_url": real_image,
            "total_streams": total_streams,
            "daily_streams": daily_streams,
            "songs_over_100m": songs_100m_count,
            "top_track": top_track_title,
            "spotify_url": f"https://open.spotify.com/artist/{a['id']}"
        }

    def auto_ingest_artist(self, query: str) -> List[Dict[str, Any]]:
        """
        Universal Search & Auto-Ingestion Engine:
        Searches Spotify API live for matching artists, checks Kworb discography,
        cross-verifies with YouTube Music stats, and auto-saves newly discovered
        artists permanently into SQLite so the catalog grows continuously.
        """
        if not query or len(query.strip()) < 2:
            return []

        clean_q = query.strip()
        ingested = []

        try:
            # 1. Query Spotify Search API live
            s_res = self.spotify.search(clean_q, search_type="artist", limit=3)
            matched = s_res.get("artists", [])
            if not matched:
                return []

            from scraper.youtube_scraper import YouTubeMusicScraper
            yt = YouTubeMusicScraper()

            for item in matched:
                aid = item.get("id")
                aname = item.get("name")
                if not aid or not aname:
                    continue

                # If already in DB with streams, skip
                existing = self.storage.get_artist_by_id(aid)
                if existing and existing.get("total_streams", 0) > 0:
                    continue

                img = item.get("image_url")
                sp_url = item.get("spotify_url", f"https://open.spotify.com/artist/{aid}")

                # 2. Check Kworb discography
                t_streams = 0
                d_streams = 0
                t_count = 0
                t_100m = 0
                try:
                    disco = self.kworb.get_artist_discography(aid, use_cache=True)
                    if disco and disco.summary:
                        t_streams = disco.summary.get("Streams", {}).get("total", 0)
                        d_streams = disco.summary.get("Daily", {}).get("total", 0)
                        t_count = disco.total_songs
                        t_100m = len([s for s in disco.songs if s.total_streams >= 100_000_000])
                except Exception:
                    pass

                # 3. Cross-platform fallback via YouTube if not on Kworb or 0 streams
                yt_country = ""
                if t_streams == 0:
                    try:
                        yt_stats = yt.get_artist_channel_stats(aname)
                        if yt_stats:
                            v = yt_stats.get("view_count", 0)
                            yt_country = yt_stats.get("country", "")
                            if not img:
                                img = yt_stats.get("avatar_url")
                            t_streams = v
                            d_streams = int(v / 1500)
                    except Exception:
                        pass

                # 4. Regional African classification
                is_af = (
                    yt_country in ["NG", "ZA", "GH", "KE", "TZ", "UG"]
                    or any(cat.get("name", "").lower() == aname.lower() for cat in ARTISTS_CATALOG)
                    or any(k in aname.lower() for k in ["mohbad", "portable", "zinoleesky", "seyi vibez", "odumodu", "chike", "young jonn", "asake", "shallipopi", "bella shmurda", "blaqbonez"])
                )

                country = "Nigeria" if is_af and (yt_country == "NG" or not yt_country) else ("South Africa" if yt_country == "ZA" else ("Ghana" if yt_country == "GH" else ("Global" if not is_af else "Nigeria")))
                flag = "🇳🇬" if country == "Nigeria" else ("🇿🇦" if country == "South Africa" else ("🇬🇭" if country == "Ghana" else "🌐"))
                genre = "Afrobeats" if is_af else "Pop / Urban"

                rec = {
                    "id": aid,
                    "name": aname,
                    "country": country,
                    "flag": flag,
                    "genre": genre,
                    "image_url": img,
                    "total_streams": t_streams,
                    "daily_streams": d_streams,
                    "monthly_listeners": 0,
                    "tracks_count": t_count,
                    "tracks_over_100m": t_100m,
                    "tracks_over_1b": 0,
                    "is_african": is_af,
                    "spotify_url": sp_url,
                }

                self.storage.upsert_artist(rec)
                ingested.append(rec)

        except Exception as e:
            print(f"[UniversalSearch] Auto-ingest failed for '{clean_q}': {e}")

        return ingested

    def get_spotify_grid_data(
        self,
        limit: int = 40,
        offset: int = 0,
        search: Optional[str] = None,
        filter_type: Optional[str] = None,
        country: Optional[str] = None,
        continent: Optional[str] = None,
        min_listeners: Optional[int] = None,
        max_listeners: Optional[int] = None,
        genre: Optional[str] = None,
        sort_by: Optional[str] = "streams"
    ) -> Dict[str, Any]:
        """
        Builds the Spotify Desktop-style Library Grid items with high-speed SQLite pagination.
        Supports filtering by continent, monthly listener tiers, club tiers, and sorting.
        """
        is_african = None
        min_streams = None

        if filter_type == "african":
            is_african = True
        elif filter_type == "global":
            is_african = False
        elif filter_type == "1b":
            min_streams = 1_000_000_000
        elif filter_type == "100m":
            min_streams = 100_000_000

        total_count = self.storage.get_artists_count(
            is_african=is_african,
            search=search,
            min_streams=min_streams,
            country=country,
            continent=continent,
            min_listeners=min_listeners,
            max_listeners=max_listeners,
            genre=genre
        )

        # Fast non-blocking response: If search returned 0 results from SQLite, return immediately
        if total_count == 0 and search:
            return {
                "items": [],
                "total": 0,
                "offset": offset,
                "limit": limit,
                "has_more": False
            }

        db_artists = self.storage.get_artists(
            is_african=is_african,
            search=search,
            min_streams=min_streams,
            country=country,
            continent=continent,
            min_listeners=min_listeners,
            max_listeners=max_listeners,
            genre=genre,
            sort_by=sort_by,
            limit=limit,
            offset=offset
        )

        grid_items = []
        for a in db_artists:
            grid_items.append({
                "id": a["id"],
                "name": a["name"],
                "type": "artist",
                "subtitle": "Artist",
                "country": a.get("country"),
                "flag": a.get("flag") or ("🌍" if a.get("is_african") else "🎵"),
                "genre": a.get("genre") or "Top Artist",
                "image_url": a.get("image_url"),
                "total_streams": a.get("total_streams", 0),
                "daily_streams": a.get("daily_streams", 0),
                "songs_over_100m": a.get("tracks_over_100m", 0),
                "top_track": None,
                "spotify_url": a.get("spotify_url") or f"https://open.spotify.com/artist/{a['id']}"
            })

        has_more = (offset + len(grid_items)) < total_count
        return {
            "items": grid_items,
            "total": total_count,
            "offset": offset,
            "limit": limit,
            "has_more": has_more
        }

    def get_african_artists_live_stats(self) -> List[Dict[str, Any]]:
        """
        Fetches stream counts for all African artists (SQLite-first <5ms, Kworb fallback).
        """
        if self.storage:
            try:
                african_ids = tuple(a["id"] for a in ARTISTS_CATALOG if a.get("country") in self.AFRICAN_COUNTRIES)
                meta_map = {a["id"]: a for a in ARTISTS_CATALOG if a.get("country") in self.AFRICAN_COUNTRIES}
                if african_ids:
                    placeholders = ",".join("?" for _ in african_ids)
                    with self.storage._get_connection() as conn:
                        rows = conn.execute(
                            f"""
                            SELECT id, name, country, flag, genre, image_url, total_streams, daily_streams,
                                   tracks_count, tracks_over_100m
                            FROM artists
                            WHERE id IN ({placeholders}) AND total_streams > 0
                            ORDER BY total_streams DESC
                            LIMIT 200
                            """,
                            african_ids,
                        ).fetchall()
                    if rows:
                        results = []
                        for idx, r in enumerate(rows, start=1):
                            meta = meta_map.get(r[0], {})
                            results.append({
                                "african_rank": idx,
                                "artist_name": meta.get("name") or r[1],
                                "artist_id": r[0],
                                "country": meta.get("country") or r[2] or "Africa",
                                "flag": meta.get("flag") or r[3] or "🌍",
                                "genre": meta.get("genre") or r[4] or "Afrobeats",
                                "image_url": r[5] or "",
                                "total_streams": int(r[6] or 0),
                                "daily_streams": int(r[7] or 0),
                                "as_lead_streams": int(r[6] or 0),
                                "as_feature_streams": 0,
                                "total_tracks": int(r[8] or 0),
                                "tracks_over_100m": int(r[9] or 0),
                                "top_track": None,
                                "top_track_streams": 0,
                                "spotify_url": f"https://open.spotify.com/artist/{r[0]}",
                            })
                        return results
            except Exception as exc:
                print(f"[african_leaderboard] SQLite fast-path error: {exc}")

        african_artists = [a for a in ARTISTS_CATALOG if a.get("country") in self.AFRICAN_COUNTRIES]

        def _fetch_one(a: Dict[str, Any]) -> Optional[Dict[str, Any]]:
            try:
                disco = self.kworb.get_artist_discography(a["id"], use_cache=True)
                total_streams = disco.summary.get("Streams", {}).get("total", 0)
                daily_streams = disco.summary.get("Daily", {}).get("total", 0)
                as_lead = disco.summary.get("Streams", {}).get("as_lead", 0)
                as_feature = disco.summary.get("Streams", {}).get("as_feature", 0)
                songs_100m = [s for s in disco.songs if s.total_streams >= 100_000_000]
                real_image = self.get_artist_real_image(a["id"], a["name"])
                return {
                    "artist_name": a["name"],
                    "artist_id": a["id"],
                    "country": a["country"],
                    "flag": a["flag"],
                    "genre": a["genre"],
                    "image_url": real_image,
                    "total_streams": total_streams,
                    "daily_streams": daily_streams,
                    "as_lead_streams": as_lead,
                    "as_feature_streams": as_feature,
                    "total_tracks": disco.total_songs,
                    "tracks_over_100m": len(songs_100m),
                    "top_track": disco.songs[0].title if disco.songs else None,
                    "top_track_streams": disco.songs[0].total_streams if disco.songs else 0,
                    "spotify_url": disco.spotify_url,
                }
            except Exception as exc:
                print(f"[live_stats] Error fetching {a['name']}: {exc}")
                return None

        results: List[Dict[str, Any]] = []
        # Cap workers at 10 to avoid flooding Kworb with simultaneous requests
        max_workers = min(10, len(african_artists))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(_fetch_one, a): a for a in african_artists}
            for future in as_completed(futures):
                result = future.result()
                if result is not None:
                    results.append(result)

        # Sort by total streams descending and assign leaderboard rank
        results.sort(key=lambda x: x["total_streams"], reverse=True)
        for idx, item in enumerate(results, start=1):
            item["african_rank"] = idx

        return results

    def get_all_100m_tracks(self) -> List[Dict[str, Any]]:
        """
        Fetches every African song with 100M+ streams, ranked by Spotify play-count.
        Queries SQLite first (<10ms) and falls back to African-only Kworb scrape if empty.
        """
        if self.storage:
            try:
                african_ids = tuple(a["id"] for a in ARTISTS_CATALOG if a.get("country") in self.AFRICAN_COUNTRIES)
                meta_map = {a["id"]: a for a in ARTISTS_CATALOG if a.get("country") in self.AFRICAN_COUNTRIES}
                if african_ids:
                    placeholders = ",".join("?" for _ in african_ids)
                    with self.storage._get_connection() as conn:
                        rows = conn.execute(
                            f"""
                            SELECT id, title, artist_id, artist_name,
                                   total_streams, daily_streams, is_lead, spotify_url
                            FROM tracks
                            WHERE artist_id IN ({placeholders}) AND total_streams >= 100000000
                            ORDER BY total_streams DESC
                            LIMIT 400
                            """,
                            african_ids,
                        ).fetchall()
                    if rows:
                        seen = set()
                        tracks = []
                        for r in rows:
                            tid, title, aid, aname, streams, daily, is_lead_val, sp_url = r
                            meta = meta_map.get(aid, {})
                            real_name = meta.get("name") or aname
                            clean_title = (title or "").lstrip("* ").strip()
                            dedup_key = (clean_title.lower(), (real_name or "").lower())
                            if not clean_title or dedup_key in seen:
                                continue
                            seen.add(dedup_key)
                            is_lead = bool(is_lead_val) if is_lead_val is not None else (not (title or "").startswith("* "))
                            tracks.append({
                                "rank": len(tracks) + 1,
                                "artist": real_name,
                                "artist_id": aid,
                                "country": meta.get("country") or "Africa",
                                "flag": meta.get("flag") or "🌍",
                                "title": clean_title,
                                "raw_title": title,
                                "is_lead_artist": is_lead,
                                "role": "Lead Artist" if is_lead else "Featured Artist",
                                "streams": int(streams or 0),
                                "daily_streams": int(daily or 0),
                                "track_id": tid,
                                "spotify_url": sp_url or (f"https://open.spotify.com/track/{tid}" if tid else ""),
                            })
                        if tracks:
                            return tracks
            except Exception as exc:
                print(f"[100m_tracks] SQLite fast-path error: {exc}")

        catalog = [a for a in ARTISTS_CATALOG if a.get("country") in self.AFRICAN_COUNTRIES]

        def _fetch_tracks(a: Dict[str, Any]) -> List[Dict[str, Any]]:
            try:
                disco = self.kworb.get_artist_discography(a["id"], use_cache=True)
                out = []
                for s in disco.songs:
                    if s.total_streams >= 100_000_000:
                        is_lead = not s.title.startswith("* ")
                        clean_title = s.title.lstrip("* ").strip()
                        out.append({
                            "artist": a["name"],
                            "artist_id": a["id"],
                            "country": a["country"],
                            "flag": a["flag"],
                            "title": clean_title,
                            "raw_title": s.title,
                            "is_lead_artist": is_lead,
                            "role": "Lead Artist" if is_lead else "Featured Artist",
                            "streams": s.total_streams,
                            "daily_streams": s.daily_streams,
                            "track_id": s.track_id,
                            "spotify_url": s.spotify_url,
                        })
                return out
            except Exception as exc:
                print(f"[100m_tracks] Error fetching songs for {a['name']}: {exc}")
                return []

        seen_tracks: set = set()
        tracks: List[Dict[str, Any]] = []

        max_workers = min(10, len(catalog))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(_fetch_tracks, a) for a in catalog]
            for future in as_completed(futures):
                for track in future.result():
                    tid = track["track_id"] or track["title"].lower()
                    if tid not in seen_tracks:
                        seen_tracks.add(tid)
                        tracks.append(track)

        tracks.sort(key=lambda x: x["streams"], reverse=True)
        for idx, t in enumerate(tracks, start=1):
            t["rank"] = idx

        return tracks
