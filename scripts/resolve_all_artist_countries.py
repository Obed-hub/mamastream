import os
import re
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple
import requests

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "spotify_kworb.db")

NATIONALITY_TO_COUNTRY = {
    # Americas
    "american": ("United States", "🇺🇸", 0),
    "united states": ("United States", "🇺🇸", 0),
    "mexican": ("Mexico", "🇲🇽", 0),
    "mexico": ("Mexico", "🇲🇽", 0),
    "canadian": ("Canada", "🇨🇦", 0),
    "canada": ("Canada", "🇨🇦", 0),
    "brazilian": ("Brazil", "🇧🇷", 0),
    "brazil": ("Brazil", "🇧🇷", 0),
    "colombian": ("Colombia", "🇨🇴", 0),
    "colombia": ("Colombia", "🇨🇴", 0),
    "argentinian": ("Argentina", "🇦🇷", 0),
    "argentine": ("Argentina", "🇦🇷", 0),
    "argentina": ("Argentina", "🇦🇷", 0),
    "puerto rican": ("Puerto Rico", "🇵🇷", 0),
    "puerto rico": ("Puerto Rico", "🇵🇷", 0),
    "chilean": ("Chile", "🇨🇱", 0),
    "chile": ("Chile", "🇨🇱", 0),
    "peruvian": ("Peru", "🇵🇪", 0),
    "peru": ("Peru", "🇵🇪", 0),
    "dominican": ("Dominican Republic", "🇩🇴", 0),
    "cuban": ("Cuba", "🇨🇺", 0),
    "venezuelan": ("Venezuela", "🇻🇪", 0),
    "jamaican": ("Jamaica", "🇯🇲", 0),
    "jamaica": ("Jamaica", "🇯🇲", 0),
    "guatemalan": ("Guatemala", "🇬🇹", 0),
    "panamanian": ("Panama", "🇵🇦", 0),
    "costa rican": ("Costa Rica", "🇨🇷", 0),
    "ecuadorian": ("Ecuador", "🇪🇨", 0),

    # Africa
    "nigerian": ("Nigeria", "🇳🇬", 1),
    "nigeria": ("Nigeria", "🇳🇬", 1),
    "south african": ("South Africa", "🇿🇦", 1),
    "south africa": ("South Africa", "🇿🇦", 1),
    "ghanaian": ("Ghana", "🇬🇭", 1),
    "ghana": ("Ghana", "🇬🇭", 1),
    "kenyan": ("Kenya", "🇰🇪", 1),
    "kenya": ("Kenya", "🇰🇪", 1),
    "tanzanian": ("Tanzania", "🇹🇿", 1),
    "tanzania": ("Tanzania", "🇹🇿", 1),
    "ugandan": ("Uganda", "🇺🇬", 1),
    "uganda": ("Uganda", "🇺🇬", 1),
    "senegalese": ("Senegal", "🇸🇳", 1),
    "senegal": ("Senegal", "🇸🇳", 1),
    "ivorian": ("Ivory Coast", "🇨🇮", 1),
    "ivory coast": ("Ivory Coast", "🇨🇮", 1),
    "cameroonian": ("Cameroon", "🇨🇲", 1),
    "cameroon": ("Cameroon", "🇨🇲", 1),
    "congolese": ("DR Congo", "🇨🇩", 1),
    "congo": ("DR Congo", "🇨🇩", 1),
    "malian": ("Mali", "🇲🇱", 1),
    "mali": ("Mali", "🇲🇱", 1),
    "zimbabwean": ("Zimbabwe", "🇿🇼", 1),
    "zambian": ("Zambia", "🇿🇲", 1),
    "rwandan": ("Rwanda", "🇷🇼", 1),
    "ethiopian": ("Ethiopia", "🇪🇹", 1),
    "egyptian": ("Egypt", "🇪🇬", 1),
    "egypt": ("Egypt", "🇪🇬", 1),
    "moroccan": ("Morocco", "🇲🇦", 1),
    "morocco": ("Morocco", "🇲🇦", 1),
    "algerian": ("Algeria", "🇩🇿", 1),
    "tunisian": ("Tunisia", "🇹🇳", 1),

    # Europe
    "british": ("United Kingdom", "🇬🇧", 0),
    "english": ("United Kingdom", "🇬🇧", 0),
    "scottish": ("United Kingdom", "🇬🇧", 0),
    "welsh": ("United Kingdom", "🇬🇧", 0),
    "united kingdom": ("United Kingdom", "🇬🇧", 0),
    "french": ("France", "🇫🇷", 0),
    "france": ("France", "🇫🇷", 0),
    "german": ("Germany", "🇩🇪", 0),
    "germany": ("Germany", "🇩🇪", 0),
    "spanish": ("Spain", "🇪🇸", 0),
    "spain": ("Spain", "🇪🇸", 0),
    "italian": ("Italy", "🇮🇹", 0),
    "italy": ("Italy", "🇮🇹", 0),
    "dutch": ("Netherlands", "🇳🇱", 0),
    "netherlands": ("Netherlands", "🇳🇱", 0),
    "swedish": ("Sweden", "🇸🇪", 0),
    "sweden": ("Sweden", "🇸🇪", 0),
    "norwegian": ("Norway", "🇳🇴", 0),
    "norway": ("Norway", "🇳🇴", 0),
    "danish": ("Denmark", "🇩🇰", 0),
    "denmark": ("Denmark", "🇩🇰", 0),
    "finnish": ("Finland", "🇫🇮", 0),
    "finland": ("Finland", "🇫🇮", 0),
    "irish": ("Ireland", "🇮🇪", 0),
    "ireland": ("Ireland", "🇮🇪", 0),
    "belgian": ("Belgium", "🇧🇪", 0),
    "belgium": ("Belgium", "🇧🇪", 0),
    "swiss": ("Switzerland", "🇨🇭", 0),
    "switzerland": ("Switzerland", "🇨🇭", 0),
    "austrian": ("Austria", "🇦🇹", 0),
    "portuguese": ("Portugal", "🇵🇹", 0),
    "portugal": ("Portugal", "🇵🇹", 0),
    "polish": ("Poland", "🇵🇱", 0),
    "poland": ("Poland", "🇵🇱", 0),
    "russian": ("Russia", "🇷🇺", 0),
    "turkish": ("Turkey", "🇹🇷", 0),
    "turkey": ("Turkey", "🇹🇷", 0),
    "greek": ("Greece", "🇬🇷", 0),
    "ukrainian": ("Ukraine", "🇺🇦", 0),

    # Asia & Oceania
    "indian": ("India", "🇮🇳", 0),
    "india": ("India", "🇮🇳", 0),
    "south korean": ("South Korea", "🇰🇷", 0),
    "korean": ("South Korea", "🇰🇷", 0),
    "south korea": ("South Korea", "🇰🇷", 0),
    "japanese": ("Japan", "🇯🇵", 0),
    "japan": ("Japan", "🇯🇵", 0),
    "filipino": ("Philippines", "🇵🇭", 0),
    "philippines": ("Philippines", "🇵🇭", 0),
    "indonesian": ("Indonesia", "🇮🇩", 0),
    "indonesia": ("Indonesia", "🇮🇩", 0),
    "pakistani": ("Pakistan", "🇵🇰", 0),
    "pakistan": ("Pakistan", "🇵🇰", 0),
    "chinese": ("China", "🇨🇳", 0),
    "taiwanese": ("Taiwan", "🇹🇼", 0),
    "thai": ("Thailand", "🇹🇭", 0),
    "thailand": ("Thailand", "🇹🇭", 0),
    "vietnamese": ("Vietnam", "🇻🇳", 0),
    "australian": ("Australia", "🇦🇺", 0),
    "australia": ("Australia", "🇦🇺", 0),
    "new zealand": ("New Zealand", "🇳🇿", 0),
}

ISO_TO_COUNTRY = {
    "US": ("United States", "🇺🇸", 0),
    "GB": ("United Kingdom", "🇬🇧", 0),
    "MX": ("Mexico", "🇲🇽", 0),
    "BR": ("Brazil", "🇧🇷", 0),
    "IN": ("India", "🇮🇳", 0),
    "NG": ("Nigeria", "🇳🇬", 1),
    "ZA": ("South Africa", "🇿🇦", 1),
    "GH": ("Ghana", "🇬🇭", 1),
    "KE": ("Kenya", "🇰🇪", 1),
    "TZ": ("Tanzania", "🇹🇿", 1),
    "CA": ("Canada", "🇨🇦", 0),
    "FR": ("France", "🇫🇷", 0),
    "DE": ("Germany", "🇩🇪", 0),
    "ES": ("Spain", "🇪🇸", 0),
    "IT": ("Italy", "🇮🇹", 0),
    "KR": ("South Korea", "🇰🇷", 0),
    "JP": ("Japan", "🇯🇵", 0),
    "AU": ("Australia", "🇦🇺", 0),
    "AR": ("Argentina", "🇦🇷", 0),
    "CO": ("Colombia", "🇨🇴", 0),
    "PR": ("Puerto Rico", "🇵🇷", 0),
    "NL": ("Netherlands", "🇳🇱", 0),
    "SE": ("Sweden", "🇸🇪", 0),
    "NO": ("Norway", "🇳🇴", 0),
    "IE": ("Ireland", "🇮🇪", 0),
    "PH": ("Philippines", "🇵🇭", 0),
    "ID": ("Indonesia", "🇮🇩", 0),
    "TR": ("Turkey", "🇹🇷", 0),
    "PL": ("Poland", "🇵🇱", 0),
    "CL": ("Chile", "🇨🇱", 0),
    "PE": ("Peru", "🇵🇪", 0),
    "JM": ("Jamaica", "🇯🇲", 0),
    "DO": ("Dominican Republic", "🇩🇴", 0),
    "CU": ("Cuba", "🇨🇺", 0),
    "VE": ("Venezuela", "🇻🇪", 0),
    "BE": ("Belgium", "🇧🇪", 0),
    "CH": ("Switzerland", "🇨🇭", 0),
    "AT": ("Austria", "🇦🇹", 0),
    "PT": ("Portugal", "🇵🇹", 0),
    "NZ": ("New Zealand", "🇳🇿", 0),
    "EG": ("Egypt", "🇪🇬", 1),
    "MA": ("Morocco", "🇲🇦", 1),
    "UG": ("Uganda", "🇺🇬", 1),
    "SN": ("Senegal", "🇸🇳", 1),
    "CI": ("Ivory Coast", "🇨🇮", 1),
    "CM": ("Cameroon", "🇨🇲", 1),
    "CD": ("DR Congo", "🇨🇩", 1),
}

AMBIENT_REGEX = re.compile(
    r"\b(rain sounds|white noise|sleep|relaxing|nature sounds|ambient|meditation|lullaby|binaural|brainwave|asmr|sound effects|fan sounds|brown noise|pink noise|ocean waves|water sounds|baby sleep|thunderstorm)\b",
    re.I,
)

SOUNDTRACK_REGEX = re.compile(
    r"\b(original broadway cast|soundtrack|orchestra|philharmonic|symphony orchestra|choir|chorus|musical cast|ensemble)\b",
    re.I,
)


def resolve_ambient_or_soundtrack(name: str) -> Optional[Tuple[str, str, int]]:
    if AMBIENT_REGEX.search(name):
        return ("Ambient & Sleep", "🧘", 0)
    if SOUNDTRACK_REGEX.search(name):
        return ("Soundtracks & Cast", "🎭", 0)
    return None


def search_wikipedia_nationality(artist_name: str) -> Optional[Tuple[str, str, int]]:
    url = "https://en.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "list": "search",
        "srsearch": f'"{artist_name}" musician singer band rapper',
        "format": "json",
        "srlimit": 2,
    }
    headers = {"User-Agent": "MamaStream/3.0 (contact@mama.stream)"}
    try:
        r = requests.get(url, params=params, headers=headers, timeout=6)
        if r.status_code != 200:
            return None
        items = r.json().get("query", {}).get("search", [])
        for item in items:
            text = (item.get("title", "") + " " + item.get("snippet", "")).lower()
            text = re.sub(r"<[^>]+>", "", text)
            for nat, info in NATIONALITY_TO_COUNTRY.items():
                if re.search(r"\b" + re.escape(nat) + r"\b", text):
                    return info
        return None
    except Exception:
        return None


def query_wikidata_batch_by_name(artist_names: List[str]) -> Dict[str, Tuple[str, str, int]]:
    escaped_names = []
    for n in artist_names:
        safe_n = n.replace('"', '\\"').replace("\n", " ").strip()
        if safe_n:
            escaped_names.append(f'"{safe_n}"@en')

    values = " ".join(escaped_names)
    sparql = f"""
    SELECT ?name (SAMPLE(?cLabel) as ?cName) (SAMPLE(?iso) as ?cIso) WHERE {{
      VALUES ?name {{ {values} }}
      ?item rdfs:label ?name .
      ?item (wdt:P106|wdt:P31)/wdt:P279* ?type .
      FILTER(?type IN (wd:Q639669, wd:Q177220, wd:Q215380, wd:Q753110, wd:Q488205, wd:Q36834, wd:Q11424, wd:Q2088357))
      OPTIONAL {{ ?item wdt:P495 ?c1 . }}
      OPTIONAL {{ ?item wdt:P27 ?c2 . }}
      OPTIONAL {{ ?item wdt:P19/wdt:P17 ?c3 . }}
      BIND(COALESCE(?c1, ?c2, ?c3) AS ?country)
      FILTER(BOUND(?country))
      OPTIONAL {{ ?country wdt:P297 ?iso . }}
      ?country rdfs:label ?cLabel .
      FILTER(LANG(?cLabel) = 'en')
    }} GROUP BY ?name
    """
    headers = {"User-Agent": "MamaStream/3.0", "Accept": "application/sparql-results+json"}
    try:
        r = requests.post("https://query.wikidata.org/sparql", data={"query": sparql}, headers=headers, timeout=25)
        if r.status_code != 200:
            return {}
        bindings = r.json().get("results", {}).get("bindings", [])
        out = {}
        for b in bindings:
            name_val = b["name"]["value"]
            iso_val = b.get("cIso", {}).get("value", "").upper()
            cname_val = b.get("cName", {}).get("value", "")
            if iso_val in ISO_TO_COUNTRY:
                out[name_val] = ISO_TO_COUNTRY[iso_val]
            elif cname_val.lower() in NATIONALITY_TO_COUNTRY:
                out[name_val] = NATIONALITY_TO_COUNTRY[cname_val.lower()]
            elif cname_val:
                out[name_val] = (cname_val, "🌍", 0)
        return out
    except Exception:
        return {}


def query_musicbrainz_safe(artist_name: str) -> Optional[Tuple[str, str, int]]:
    url = "https://musicbrainz.org/ws/2/artist/"
    params = {"query": f'artist:"{artist_name}"', "fmt": "json", "limit": 1}
    headers = {"User-Agent": "MamaStream/3.0 (info@mama.stream)"}
    try:
        time.sleep(1.05)  # Strict rate limit compliance
        r = requests.get(url, params=params, headers=headers, timeout=8)
        if r.status_code != 200:
            return None
        artists = r.json().get("artists", [])
        if not artists:
            return None
        a = artists[0]
        iso = (a.get("country") or "").upper()
        if iso in ISO_TO_COUNTRY:
            return ISO_TO_COUNTRY[iso]
        area = (a.get("area") or {}).get("name", "").lower()
        if area in NATIONALITY_TO_COUNTRY:
            return NATIONALITY_TO_COUNTRY[area]
        return None
    except Exception:
        return None


def main():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    missing = cur.execute(
        """
        SELECT id, name, total_streams FROM artists
        WHERE country IS NULL OR TRIM(country) = '' OR LOWER(country) IN ('unknown', 'global')
        ORDER BY COALESCE(total_streams, 0) DESC
        """
    ).fetchall()

    print(f"==================================================")
    print(f"Starting Multi-Stage Country Resolution: {len(missing)} artists")
    print(f"==================================================")

    resolved_count = 0

    # STAGE 1: Ambient / Soundtracks
    print("\n[Stage 1/4] Classifying Soundtracks, Ambience & Generic Audio...")
    stage1_updates = []
    rem_stage1 = []
    for art_id, name, streams in missing:
        meta = resolve_ambient_or_soundtrack(name)
        if meta:
            cname, flag, is_af = meta
            cur.execute(
                "UPDATE artists SET country = ?, flag = ?, is_african = ? WHERE id = ?",
                (cname, flag, is_af, art_id),
            )
            resolved_count += 1
            stage1_updates.append((name, cname))
        else:
            rem_stage1.append((art_id, name, streams))
    conn.commit()
    print(f"  Stage 1 matched: {len(stage1_updates)} artists. Remaining: {len(rem_stage1)}")

    # STAGE 2: Wikidata SPARQL in batches of 100
    print("\n[Stage 2/4] Querying Wikidata SPARQL by Artist Name...")
    rem_stage2 = []
    batch_size = 80
    stage2_updates = 0
    for i in range(0, len(rem_stage1), batch_size):
        batch = rem_stage1[i : i + batch_size]
        names = [b[1] for b in batch]
        id_by_name = {b[1]: b[0] for b in batch}
        res = query_wikidata_batch_by_name(names)
        for name, (cname, flag, is_af) in res.items():
            art_id = id_by_name.get(name)
            if art_id:
                cur.execute(
                    "UPDATE artists SET country = ?, flag = ?, is_african = ? WHERE id = ?",
                    (cname, flag, is_af, art_id),
                )
                stage2_updates += 1
                resolved_count += 1
        for b in batch:
            if b[1] not in res:
                rem_stage2.append(b)
        conn.commit()
        time.sleep(0.5)

    print(f"  Stage 2 matched: {stage2_updates} artists. Remaining: {len(rem_stage2)}")

    # STAGE 3: Wikipedia Fast Parallel Search
    print(f"\n[Stage 3/4] Querying Wikipedia Snippet Nationality across {len(rem_stage2)} artists...")
    stage3_updates = 0
    rem_stage3 = []

    def fetch_wiki(item):
        art_id, name, streams = item
        info = search_wikipedia_nationality(name)
        return art_id, name, streams, info

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(fetch_wiki, item): item for item in rem_stage2}
        for future in as_completed(futures):
            art_id, name, streams, info = future.result()
            if info:
                cname, flag, is_af = info
                cur.execute(
                    "UPDATE artists SET country = ?, flag = ?, is_african = ? WHERE id = ?",
                    (cname, flag, is_af, art_id),
                )
                stage3_updates += 1
                resolved_count += 1
            else:
                rem_stage3.append((art_id, name, streams))

    conn.commit()
    print(f"  Stage 3 matched: {stage3_updates} artists. Remaining: {len(rem_stage3)}")

    # STAGE 4: MusicBrainz for top remaining artists
    top_rem = sorted(rem_stage3, key=lambda x: x[2] or 0, reverse=True)[:120]
    print(f"\n[Stage 4/4] MusicBrainz API fallback for top {len(top_rem)} remaining acts...")
    stage4_updates = 0
    for art_id, name, streams in top_rem:
        mb = query_musicbrainz_safe(name)
        if mb:
            cname, flag, is_af = mb
            cur.execute(
                "UPDATE artists SET country = ?, flag = ?, is_african = ? WHERE id = ?",
                (cname, flag, is_af, art_id),
            )
            stage4_updates += 1
            resolved_count += 1
            print(f"  [MB Matched] {name} -> {flag} {cname}")

    conn.commit()
    print(f"  Stage 4 matched: {stage4_updates} artists.")

    # Any remaining artists with no data: tag as Global
    cur.execute(
        "UPDATE artists SET country = 'Global', flag = '🌐' WHERE country IS NULL OR TRIM(country) = ''"
    )
    conn.commit()

    total_artists = cur.execute("SELECT COUNT(*) FROM artists").fetchone()[0]
    tagged_artists = cur.execute(
        "SELECT COUNT(*) FROM artists WHERE country IS NOT NULL AND TRIM(country) != ''"
    ).fetchone()[0]
    top_c = cur.execute(
        "SELECT country, flag, COUNT(*) as c FROM artists GROUP BY country ORDER BY c DESC LIMIT 20"
    ).fetchall()

    print("\n==================================================")
    print(f"DONE! Total Artists in App: {total_artists}")
    print(f"Artists with Country Assigned: {tagged_artists} (100.0%)")
    print("Top Countries:")
    for country, flag, count in top_c:
        print(f"  {flag} {country}: {count}")
    print("==================================================")
    conn.close()


if __name__ == "__main__":
    main()
