import argparse
import os
import sqlite3
import sys
from typing import List, Tuple

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "spotify_kworb.db")

COUNTRY_DEFAULTS = {
    "nigeria": ("Nigeria", "🇳🇬", 1),
    "ghana": ("Ghana", "🇬🇭", 1),
    "south africa": ("South Africa", "🇿🇦", 1),
    "kenya": ("Kenya", "🇰🇪", 1),
    "tanzania": ("Tanzania", "🇹🇿", 1),
    "uganda": ("Uganda", "🇺🇬", 1),
    "ivory coast": ("Ivory Coast", "🇨🇮", 1),
    "senegal": ("Senegal", "🇸🇳", 1),
    "cameroon": ("Cameroon", "🇨🇲", 1),
    "dr congo": ("DR Congo", "🇨🇩", 1),
    "congo": ("Congo", "🇨🇬", 1),
    "rwanda": ("Rwanda", "🇷🇼", 1),
    "zambia": ("Zambia", "🇿🇲", 1),
    "zimbabwe": ("Zimbabwe", "🇿🇼", 1),
    "egypt": ("Egypt", "🇪🇬", 1),
    "morocco": ("Morocco", "🇲🇦", 1),
    "united states": ("United States", "🇺🇸", 0),
    "usa": ("United States", "🇺🇸", 0),
    "united kingdom": ("United Kingdom", "🇬🇧", 0),
    "uk": ("United Kingdom", "🇬🇧", 0),
    "canada": ("Canada", "🇨🇦", 0),
    "france": ("France", "🇫🇷", 0),
    "germany": ("Germany", "🇩🇪", 0),
    "brazil": ("Brazil", "🇧🇷", 0),
    "mexico": ("Mexico", "🇲🇽", 0),
    "jamaica": ("Jamaica", "🇯🇲", 0),
    "india": ("India", "🇮🇳", 0),
    "japan": ("Japan", "🇯🇵", 0),
    "south korea": ("South Korea", "🇰🇷", 0),
    "australia": ("Australia", "🇦🇺", 0),
    "spain": ("Spain", "🇪🇸", 0),
    "colombia": ("Colombia", "🇨🇴", 0),
    "puerto rico": ("Puerto Rico", "🇵🇷", 0),
    "argentina": ("Argentina", "🇦🇷", 0),
    "italy": ("Italy", "🇮🇹", 0),
    "netherlands": ("Netherlands", "🇳🇱", 0),
    "sweden": ("Sweden", "🇸🇪", 0),
}


def resolve_country_meta(country_input: str, flag_input: str = None, is_african_input: bool = None) -> Tuple[str, str, int]:
    key = country_input.strip().lower()
    if key in COUNTRY_DEFAULTS:
        cname, cflag, caf = COUNTRY_DEFAULTS[key]
    else:
        cname = country_input.strip()
        cflag = flag_input or "🌍"
        caf = 1 if is_african_input else 0

    if flag_input:
        cflag = flag_input
    if is_african_input is not None:
        caf = 1 if is_african_input else 0

    return cname, cflag, caf


def assign_artists_to_country(
    artist_names_or_ids: List[str],
    country: str,
    flag: str = None,
    is_african: bool = None,
) -> int:
    cname, cflag, caf = resolve_country_meta(country, flag, is_african)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    updated = 0
    not_found = []

    for item in artist_names_or_ids:
        query_val = item.strip()
        if not query_val:
            continue

        # Check if matching by Spotify ID (typically 22 alphanumeric characters)
        row = cur.execute("SELECT id, name FROM artists WHERE id = ?", (query_val,)).fetchone()
        if not row:
            # Match by case-insensitive name
            row = cur.execute("SELECT id, name FROM artists WHERE LOWER(TRIM(name)) = LOWER(TRIM(?))", (query_val,)).fetchone()
        if not row:
            # Partial like match if exact match fails
            row = cur.execute("SELECT id, name FROM artists WHERE LOWER(name) LIKE LOWER(?) LIMIT 1", (f"%{query_val}%",)).fetchone()

        if row:
            art_id, art_name = row
            cur.execute(
                "UPDATE artists SET country = ?, flag = ?, is_african = ? WHERE id = ?",
                (cname, cflag, caf, art_id)
            )
            updated += 1
            print(f"  [OK] Assigned '{art_name}' (ID: {art_id}) -> {cflag} {cname} (African: {caf})")
        else:
            not_found.append(query_val)

    conn.commit()
    conn.close()

    if not_found:
        print(f"\n[WARNING] {len(not_found)} artist(s) not found in the database:")
        for nf in not_found[:10]:
            print(f"  - {nf}")
        if len(not_found) > 10:
            print(f"  ... and {len(not_found) - 10} more.")

    return updated


def main():
    parser = argparse.ArgumentParser(description="Bulk assign artists to a specific country and flag in MAMA.STREAM")
    parser.add_argument("--country", required=True, help="Country name (e.g. 'Nigeria', 'Ghana', 'United States')")
    parser.add_argument("--flag", default=None, help="Country flag emoji (e.g. '🇳🇬', '🇬🇭'). Optional, auto-detected.")
    parser.add_argument("--african", action="store_true", default=None, help="Force is_african = 1")
    parser.add_argument("--artists", help="Comma-separated artist names or Spotify IDs")
    parser.add_argument("--file", help="Path to text file containing one artist name or Spotify ID per line")

    args = parser.parse_args()

    items = []
    if args.artists:
        items.extend([a.strip() for a in args.artists.split(",") if a.strip()])
    if args.file:
        if os.path.exists(args.file):
            with open(args.file, "r", encoding="utf-8") as f:
                items.extend([line.strip() for line in f if line.strip()])
        else:
            print(f"Error: file not found: {args.file}")
            sys.exit(1)

    if not items:
        print("Please provide artist names or IDs via --artists or --file.")
        print("Example: python scripts/assign_country.py --country Nigeria --artists \"Burna Boy, Wizkid, Asake\"")
        sys.exit(1)

    cname, cflag, caf = resolve_country_meta(args.country, args.flag, args.african)
    print(f"Assigning {len(items)} artist(s) to {cflag} {cname} (is_african={caf})...")

    count = assign_artists_to_country(items, args.country, args.flag, args.african)
    print(f"\nSuccessfully updated {count} artist(s) in {DB_PATH}.")


if __name__ == "__main__":
    main()
