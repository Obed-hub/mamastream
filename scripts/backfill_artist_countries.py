import sqlite3
import time
import requests
from typing import Dict, Tuple, List

DB_PATH = "data/spotify_kworb.db"
WIKIDATA_URL = "https://query.wikidata.org/sparql"
MB_URL = "https://musicbrainz.org/ws/2/artist/"
HEADERS = {
    "User-Agent": "MamaStreamBot/1.0 (https://mama.stream)",
    "Accept": "application/sparql-results+json",
}

AFRICAN_CODES = {
    "NG", "ZA", "GH", "KE", "TZ", "UG", "SN", "CI", "CM", "CD", "CG", "EG", "MA",
    "DZ", "TN", "ET", "RW", "ZW", "ZM", "AO", "MZ", "ML", "BJ", "TG", "NE", "BF",
    "GN", "SL", "LR", "GM", "CV", "MU", "NA", "BW", "MW", "SD", "SS", "SO", "LY",
}

NORMALIZE_NAME = {
    "United States of America": "United States",
    "People's Republic of China": "China",
    "Republic of Korea": "South Korea",
    "South Korea": "South Korea",
    "United Kingdom of Great Britain and Northern Ireland": "United Kingdom",
    "Kingdom of the Netherlands": "Netherlands",
    "Russian Federation": "Russia",
    "Côte d'Ivoire": "Ivory Coast",
    "Democratic Republic of the Congo": "DR Congo",
}

CODE_TO_NAME = {
    "US": "United States", "GB": "United Kingdom", "NG": "Nigeria", "ZA": "South Africa",
    "GH": "Ghana", "KE": "Kenya", "TZ": "Tanzania", "CA": "Canada", "FR": "France",
    "DE": "Germany", "BR": "Brazil", "KR": "South Korea", "JP": "Japan", "IN": "India",
    "AU": "Australia", "MX": "Mexico", "CO": "Colombia", "PR": "Puerto Rico", "ES": "Spain",
    "IT": "Italy", "NL": "Netherlands", "SE": "Sweden", "NO": "Norway", "AR": "Argentina",
    "JM": "Jamaica", "SN": "Senegal", "CI": "Ivory Coast", "CM": "Cameroon", "EG": "Egypt",
    "MA": "Morocco", "UG": "Uganda", "ET": "Ethiopia", "CD": "DR Congo", "PT": "Portugal",
    "BE": "Belgium", "IE": "Ireland", "NZ": "New Zealand", "PH": "Philippines", "ID": "Indonesia",
    "TR": "Turkey", "PL": "Poland", "CL": "Chile", "PE": "Peru", "CU": "Cuba", "DO": "Dominican Republic",
}


def iso_to_flag(code: str) -> str:
    code = (code or "").strip().upper()
    if len(code) != 2 or not code.isalpha():
        return "🌍"
    return "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in code)


def query_wikidata_batch(spotify_ids: List[str]) -> Dict[str, Tuple[str, str, int]]:
    values = " ".join(f'"{sid}"' for sid in spotify_ids)
    sparql = f"""
    SELECT ?sid (SAMPLE(?countryLabel) AS ?cName) (SAMPLE(?iso) AS ?cIso) WHERE {{
      VALUES ?sid {{ {values} }}
      ?artist wdt:P1902 ?sid .
      OPTIONAL {{ ?artist wdt:P495 ?c1 . }}
      OPTIONAL {{ ?artist wdt:P27 ?c2 . }}
      BIND(COALESCE(?c1, ?c2) AS ?country)
      FILTER(BOUND(?country))
      OPTIONAL {{ ?country wdt:P297 ?iso . }}
      ?country rdfs:label ?countryLabel .
      FILTER(LANG(?countryLabel) = "en")
    }}
    GROUP BY ?sid
    """
    try:
        r = requests.post(WIKIDATA_URL, data={"query": sparql}, headers=HEADERS, timeout=25)
        if r.status_code != 200:
            return {}
        data = r.json().get("results", {}).get("bindings", [])
        out: Dict[str, Tuple[str, str, int]] = {}
        for row in data:
            sid = row["sid"]["value"]
            raw_name = row.get("cName", {}).get("value", "")
            iso = row.get("cIso", {}).get("value", "").upper()
            name = NORMALIZE_NAME.get(raw_name, raw_name)
            if not name and iso in CODE_TO_NAME:
                name = CODE_TO_NAME[iso]
            if name:
                flag = iso_to_flag(iso) if iso else "🌍"
                is_af = 1 if iso in AFRICAN_CODES else 0
                out[sid] = (name, flag, is_af)
        return out
    except Exception:
        return {}


def query_musicbrainz(artist_name: str) -> Tuple[str, str, int] | None:
    try:
        r = requests.get(
            MB_URL,
            params={"query": f'artist:"{artist_name}"', "fmt": "json", "limit": 1},
            headers={"User-Agent": "MamaStreamBot/1.0 (https://mama.stream)"},
            timeout=8,
        )
        if r.status_code != 200:
            return None
        artists = r.json().get("artists", [])
        if not artists:
            return None
        a = artists[0]
        if a.get("score", 0) < 85:
            return None
        iso = (a.get("country") or "").upper()
        area_name = (a.get("area") or {}).get("name", "")
        if not iso and not area_name:
            return None
        name = CODE_TO_NAME.get(iso) or NORMALIZE_NAME.get(area_name, area_name)
        if not name:
            return None
        flag = iso_to_flag(iso) if iso else "🌍"
        is_af = 1 if iso in AFRICAN_CODES else 0
        return (name, flag, is_af)
    except Exception:
        return None


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    missing = cur.execute(
        """
        SELECT id, name FROM artists
        WHERE country IS NULL OR TRIM(country) = '' OR LOWER(country) IN ('unknown', 'global')
        ORDER BY COALESCE(total_streams, 0) DESC
        """
    ).fetchall()
    print(f"Artists missing country: {len(missing)}")

    # 1. Wikidata bulk batches of 150
    updated_wd = 0
    batch_size = 150
    for i in range(0, len(missing), batch_size):
        batch = missing[i : i + batch_size]
        ids = [row[0] for row in batch]
        res = query_wikidata_batch(ids)
        for sid, (cname, flag, is_af) in res.items():
            cur.execute(
                "UPDATE artists SET country = ?, flag = ?, is_african = CASE WHEN is_african = 1 THEN 1 ELSE ? END WHERE id = ?",
                (cname, flag, is_af, sid),
            )
            updated_wd += 1
        conn.commit()
        if (i // batch_size) % 5 == 0 or i + batch_size >= len(missing):
            print(f"  Wikidata batch {i // batch_size + 1}/{(len(missing) + batch_size - 1) // batch_size}: +{len(res)} (total {updated_wd})")
        time.sleep(0.4)

    # 2. MusicBrainz fallback for top 100 still missing
    still_missing = cur.execute(
        """
        SELECT id, name FROM artists
        WHERE country IS NULL OR TRIM(country) = '' OR LOWER(country) IN ('unknown', 'global')
        ORDER BY COALESCE(total_streams, 0) DESC
        LIMIT 100
        """
    ).fetchall()
    print(f"Running MusicBrainz fallback for top {len(still_missing)} remaining artists...")
    updated_mb = 0
    for sid, name in still_missing:
        mb = query_musicbrainz(name)
        if mb:
            cname, flag, is_af = mb
            cur.execute(
                "UPDATE artists SET country = ?, flag = ?, is_african = CASE WHEN is_african = 1 THEN 1 ELSE ? END WHERE id = ?",
                (cname, flag, is_af, sid),
            )
            updated_mb += 1
        time.sleep(1.05)  # Respect MusicBrainz 1 req/sec rate limit
    conn.commit()

    total_with_country = cur.execute(
        "SELECT COUNT(*) FROM artists WHERE country IS NOT NULL AND TRIM(country) != '' AND LOWER(country) NOT IN ('unknown', 'global')"
    ).fetchone()[0]
    print(f"Done! Wikidata updated: {updated_wd}, MusicBrainz updated: {updated_mb}. Total artists with country now: {total_with_country}")
    conn.close()


if __name__ == "__main__":
    main()
