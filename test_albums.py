from scraper.album_scraper import AlbumScraper
from scraper.storage import StorageEngine
import time

s = StorageEngine()
scraper = AlbumScraper()

artists_to_test = ['Burna Boy', 'Wizkid', 'Davido', 'Berri Tiga', 'Asake', 'Tyla']
for name in artists_to_test:
    art = s.get_artist_by_name(name)
    if not art:
        print(f"Artist not found in DB: {name}")
        continue
    t0 = time.time()
    albs = scraper.get_artist_albums_with_streams(art['id'], art['name'], total_artist_streams=art.get('total_streams', 0))
    dt = time.time() - t0
    print(f"{name} (id={art['id']}): {len(albs)} albums in {dt:.3f}s")
    if albs:
        print("   Sample:", albs[0].get('title'), "streams:", albs[0].get('total_streams'))
