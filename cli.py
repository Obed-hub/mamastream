import time
import typer
from typing import Optional
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.progress import Progress, SpinnerColumn, TextColumn

from scraper.kworb_scraper import KworbScraper
from scraper.spotify_scraper import SpotifyScraper
from scraper.storage import StorageEngine
from scraper.live_monitor import LiveMonitor
from scraper.african_music import AfricanMusicEngine, HISTORICAL_MILESTONES
from scraper.chartmasters_scraper import ChartMastersScraper
from scraper.comparator import ArtistComparator
from scraper.firebase_sync import FirebaseDatabaseSync
from scraper.analytics_extras import SpotifyRoyaltyCalculator, ALL_TIME_AFRICAN_ALBUMS
from scraper.seo_milestones import MilestoneRadar, FASTEST_TO_ONE_BILLION, SEO_KEYWORD_DEMAND_DATA, STREAMING_FAQS
from scraper.audiomack_scraper import AudiomackScraper
from scraper.youtube_scraper import YouTubeMusicScraper
from scraper.db_sync import run_full_db_sync
from scraper.utils import format_compact_number, extract_spotify_id

cli = typer.Typer(
    name="spotify-kworb-scraper",
    help="Live Spotify & Kworb Stream Scraper CLI - Real-time streams, charts, and listeners.",
    add_completion=False,
)
console = Console()
kworb = KworbScraper()
spotify = SpotifyScraper()
storage = StorageEngine()
african_engine = AfricanMusicEngine(kworb=kworb)
chartmasters = ChartMastersScraper()
comparator = ArtistComparator(storage=storage)
fb_sync = FirebaseDatabaseSync(storage=storage)
milestone_radar = MilestoneRadar(db_path=storage.db_path)
audiomack = AudiomackScraper()
youtube = YouTubeMusicScraper()

def style_rank_change(change: str) -> Text:
    """Formats rank change badge (+2, -3, =, NEW)."""
    if change.startswith("+"):
        return Text(f"▲ {change}", style="bold green")
    elif change.startswith("-"):
        return Text(f"▼ {change}", style="bold red")
    elif change == "NEW":
        return Text("★ NEW", style="bold yellow")
    return Text("=  ", style="dim white")

@cli.command("daily")
def daily_chart(
    country: str = typer.Option("global", "--country", "-c", help="Country code (global, us, uk, de, br, etc.)"),
    limit: int = typer.Option(25, "--limit", "-l", help="Number of tracks to show"),
    fresh: bool = typer.Option(False, "--fresh", "-f", help="Bypass cache and scrape fresh"),
):
    """View Spotify Daily Chart with stream tallies and rank movements."""
    with Progress(SpinnerColumn(), TextColumn("[bold green]Scraping daily chart..."), console=console) as p:
        p.add_task("scrape", total=None)
        chart = kworb.get_daily_chart(country=country, use_cache=not fresh)

    table = Table(
        title=f"{chart.flag} Spotify Daily Top Tracks - {chart.country_name} ({chart.total_entries} tracks tracked)",
        header_style="bold magenta",
        show_lines=False,
    )
    table.add_column("Rank", justify="right", style="cyan", width=6)
    table.add_column("Move", justify="center", width=8)
    table.add_column("Title & Artist", style="bold white", min_width=30)
    table.add_column("Daily Streams", justify="right", style="green")
    table.add_column("Daily +/-", justify="right")
    table.add_column("7-Day Streams", justify="right", style="yellow")
    table.add_column("Total Streams", justify="right", style="bright_blue")
    table.add_column("Peak", justify="center", style="dim")

    for e in chart.entries[:limit]:
        change_text = style_rank_change(e.change)
        daily_diff_style = "green" if e.daily_streams_change > 0 else "red" if e.daily_streams_change < 0 else "dim"
        daily_diff_str = f"{e.daily_streams_change:+,}" if e.daily_streams_change != 0 else "-"
        
        table.add_row(
            f"#{e.rank}",
            change_text,
            f"{e.title} [dim]by[/dim] [italic]{e.artist}[/italic]",
            f"{e.daily_streams:,}",
            Text(daily_diff_str, style=daily_diff_style),
            f"{e.seven_day_streams:,}",
            f"{e.total_streams:,}",
            f"#{e.peak_rank} {e.peak_count}",
        )

    console.print(table)
    console.print(f"[dim]Data updated: {chart.updated_at} | Stored in SQLite: spotify_kworb.db[/dim]\n")

@cli.command("weekly")
def weekly_chart(
    country: str = typer.Option("global", "--country", "-c", help="Country code"),
    limit: int = typer.Option(25, "--limit", "-l", help="Number of tracks"),
):
    """View Spotify Weekly Chart with 7-day stream counts."""
    with Progress(SpinnerColumn(), TextColumn("[bold green]Scraping weekly chart..."), console=console) as p:
        p.add_task("scrape", total=None)
        chart = kworb.get_weekly_chart(country=country)

    table = Table(
        title=f"{chart.flag} Spotify Weekly Top Tracks - {chart.country_name}",
        header_style="bold magenta",
    )
    table.add_column("Rank", justify="right", style="cyan", width=6)
    table.add_column("Move", justify="center", width=8)
    table.add_column("Title & Artist", style="bold white", min_width=30)
    table.add_column("Weekly Streams", justify="right", style="yellow")
    table.add_column("Total Streams", justify="right", style="bright_blue")
    table.add_column("Days", justify="right", style="dim")
    table.add_column("Peak", justify="center", style="dim")

    for e in chart.entries[:limit]:
        table.add_row(
            f"#{e.rank}",
            style_rank_change(e.change),
            f"{e.title} [dim]by[/dim] [italic]{e.artist}[/italic]",
            f"{e.seven_day_streams:,}",
            f"{e.total_streams:,}",
            str(e.days_on_chart),
            f"#{e.peak_rank} {e.peak_count}",
        )

    console.print(table)

@cli.command("artists")
def top_artists(
    limit: int = typer.Option(20, "--limit", "-l", help="Number of artists"),
):
    """View Most Streamed Artists of All Time on Spotify."""
    with Progress(SpinnerColumn(), TextColumn("[bold green]Scraping top artists..."), console=console) as p:
        p.add_task("scrape", total=None)
        artists = kworb.get_top_artists(limit=limit)

    table = Table(
        title="👑 Most Streamed Artists of All Time on Spotify",
        header_style="bold gold1",
    )
    table.add_column("Rank", justify="right", style="cyan", width=6)
    table.add_column("Artist Name", style="bold white", min_width=20)
    table.add_column("Total Streams", justify="right", style="green")
    table.add_column("Daily Streams", justify="right", style="yellow")
    table.add_column("Lead Streams", justify="right", style="bright_blue")
    table.add_column("Feat Streams", justify="right", style="magenta")
    table.add_column("Spotify ID", justify="center", style="dim")

    for a in artists:
        table.add_row(
            f"#{a.rank}",
            a.artist_name,
            f"{a.total_streams:,} [dim]({format_compact_number(a.total_streams)})[/dim]",
            f"{a.daily_streams:,} [dim]({format_compact_number(a.daily_streams)})[/dim]",
            format_compact_number(a.lead_streams),
            format_compact_number(a.feat_streams),
            a.artist_id or "-",
        )

    console.print(table)

@cli.command("listeners")
def top_listeners(
    limit: int = typer.Option(20, "--limit", "-l", help="Number of artists"),
):
    """View Top Artists by Monthly Listeners on Spotify."""
    with Progress(SpinnerColumn(), TextColumn("[bold green]Scraping monthly listeners..."), console=console) as p:
        p.add_task("scrape", total=None)
        listeners = kworb.get_top_listeners(limit=limit)

    table = Table(
        title="🎧 Top Artists by Monthly Listeners on Spotify",
        header_style="bold green",
    )
    table.add_column("Rank", justify="right", style="cyan", width=6)
    table.add_column("Artist Name", style="bold white", min_width=22)
    table.add_column("Monthly Listeners", justify="right", style="bold green")
    table.add_column("Daily Change", justify="right")
    table.add_column("Peak Rank", justify="center", style="yellow")
    table.add_column("Peak Listeners", justify="right", style="dim")

    for l in listeners:
        diff_style = "green" if l.daily_change > 0 else "red" if l.daily_change < 0 else "dim"
        diff_str = f"{l.daily_change:+,}" if l.daily_change != 0 else "-"
        table.add_row(
            f"#{l.rank}",
            l.artist_name,
            f"{l.monthly_listeners:,}",
            Text(diff_str, style=diff_style),
            f"#{l.peak_rank}",
            f"{l.peak_listeners:,}",
        )

    console.print(table)

@cli.command("artist")
def artist_discography(
    artist_id: str = typer.Argument(..., help="Spotify Artist ID (e.g. 3TVXtAsR1Inumwj472S9r4 or URL)"),
    limit: int = typer.Option(25, "--limit", "-l", help="Number of songs to display"),
):
    """View complete track stream breakdown for an artist."""
    clean_id = extract_spotify_id(artist_id) or artist_id
    with Progress(SpinnerColumn(), TextColumn(f"[bold green]Fetching discography for {clean_id}..."), console=console) as p:
        p.add_task("scrape", total=None)
        disco = kworb.get_artist_discography(clean_id)

    # Print summary panel
    sum_text = ""
    for metric, vals in disco.summary.items():
        sum_text += f"[bold]{metric}:[/bold] Total: {vals.get('total', 0):,} | Lead: {vals.get('as_lead', 0):,} | Feat: {vals.get('as_feature', 0):,}\n"

    console.print(Panel(
        f"[bold cyan]{disco.artist_name}[/bold cyan] [dim]({disco.spotify_url})[/dim]\n"
        f"Total Songs Tracked: [bold green]{disco.total_songs}[/bold green]\n\n"
        f"{sum_text.strip()}",
        title="Artist Profile & Streaming Summary",
        border_style="green",
    ))

    table = Table(
        title=f"🎵 {disco.artist_name} - Song Streams Breakdown",
        header_style="bold magenta",
    )
    table.add_column("Rank", justify="right", style="cyan", width=6)
    table.add_column("Song Title", style="bold white", min_width=30)
    table.add_column("Total Streams", justify="right", style="bright_blue")
    table.add_column("Daily Streams", justify="right", style="green")
    table.add_column("Track ID", style="dim")

    for s in disco.songs[:limit]:
        table.add_row(
            f"#{s.rank}",
            s.title,
            f"{s.total_streams:,}",
            f"{s.daily_streams:,}" if s.daily_streams > 0 else "-",
            s.track_id or "-",
        )

    console.print(table)

@cli.command("track")
def track_breakdown(
    track_id: str = typer.Argument(..., help="Spotify Track ID (e.g. 2sFepQNyl1WjpROruP8bJ0 or URL)"),
):
    """View country-by-country stream breakdown for a track."""
    clean_id = extract_spotify_id(track_id) or track_id
    with Progress(SpinnerColumn(), TextColumn(f"[bold green]Fetching stats for track {clean_id}..."), console=console) as p:
        p.add_task("scrape", total=None)
        track = kworb.get_track_breakdown(clean_id)

    title_display = f"{track.title} [dim]by[/dim] {track.artist}" if track.artist else track.title
    console.print(Panel(
        f"[bold white]{title_display}[/bold white]\n"
        f"Spotify URL: [cyan]{track.spotify_url}[/cyan]\n"
        f"Global Streams: [bold green]{track.total_global_streams:,}[/bold green]" if track.total_global_streams else "",
        title="Track Overview",
        border_style="cyan",
    ))

    table = Table(title="🌍 Country Breakdown (Rank & Streams)", header_style="bold yellow")
    table.add_column("Country", style="bold white", width=18)
    table.add_column("Total Streams", justify="right", style="green")
    table.add_column("Peak Rank", justify="center", style="yellow")
    table.add_column("Peak Streams", justify="right", style="dim")

    for c in track.countries[:25]:
        table.add_row(
            f"{c.country_name} ({c.country_code})",
            f"{c.total_streams:,}" if c.total_streams else "-",
            f"#{c.peak_rank}" if c.peak_rank else "-",
            f"{c.peak_streams:,}" if c.peak_streams else "-",
        )

    console.print(table)

@cli.command("spotify-charts")
def official_spotify_charts():
    """View official Spotify Public Charts (charts.spotify.com)."""
    with Progress(SpinnerColumn(), TextColumn("[bold green]Querying charts.spotify.com..."), console=console) as p:
        p.add_task("scrape", total=None)
        charts = spotify.get_public_charts()

    for c in charts:
        table = Table(title=f"🟢 {c.title} ({c.date})", header_style="bold green")
        table.add_column("Rank", justify="right", style="cyan", width=6)
        if c.entity_type == "TRACK":
            table.add_column("Track Name", style="bold white", min_width=25)
            table.add_column("Artists", style="dim")
            table.add_column("Chart Streak", justify="center")
            for e in c.entries[:15]:
                table.add_row(
                    f"#{e.get('rank')}",
                    e.get("title", ""),
                    e.get("artist_names", ""),
                    f"{e.get('appearances', 0)} wks",
                )
        elif c.entity_type == "ARTIST":
            table.add_column("Artist Name", style="bold white", min_width=25)
            table.add_column("Peak", justify="center")
            table.add_column("Streak", justify="center")
            for e in c.entries[:15]:
                table.add_row(
                    f"#{e.get('rank')}",
                    e.get("artist_name", ""),
                    f"#{e.get('peak_rank')}",
                    f"{e.get('appearances', 0)} wks",
                )
        console.print(table)

@cli.command("monitor")
def live_monitor(
    country: str = typer.Option("global", "--country", "-c", help="Country to monitor"),
    interval: int = typer.Option(60, "--interval", "-i", help="Poll interval in seconds"),
):
    """Start continuous live monitoring ticker for Spotify charts."""
    console.print(Panel(
        f"[bold green]Starting Spotify & Kworb Live Monitor[/bold green]\n"
        f"Country: [cyan]{country.upper()}[/cyan] | Poll Interval: [yellow]{interval}s[/yellow]\n"
        f"Press Ctrl+C to exit.",
        border_style="green",
    ))

    m = LiveMonitor(scraper=kworb, storage=storage, poll_interval=interval, countries=[country])
    try:
        while True:
            console.print(f"[dim]{time.strftime('%H:%M:%S')} Checking for chart updates...[/dim]")
            diff = m.check_for_updates(country=country)
            if diff:
                if diff.top_climbers:
                    console.print(f"[bold green]🚀 {len(diff.top_climbers)} Top Climbers Detected:[/bold green]")
                    for c in diff.top_climbers:
                        console.print(f"  • #{c['rank']} ({c['jump']}) [bold]{c['title']}[/bold] by {c['artist']} ({c['streams']:,} streams)")
                if diff.new_entries:
                    console.print(f"[bold yellow]⭐ {len(diff.new_entries)} New Entries Detected:[/bold yellow]")
                    for n in diff.new_entries:
                        console.print(f"  • #{n['rank']} [bold]{n['title']}[/bold] by {n['artist']}")
                if not diff.top_climbers and not diff.new_entries:
                    console.print(f"[green]✔ Chart confirmed current ({diff.total_tracks_tracked} tracks tracked)[/green]")
            time.sleep(interval)
    except KeyboardInterrupt:
        console.print("\n[yellow]Live monitor stopped by user.[/yellow]")

@cli.command("export")
def export_command(
    type: str = typer.Option("daily", "--type", "-t", help="daily, weekly, artists, listeners"),
    country: str = typer.Option("global", "--country", "-c"),
    format: str = typer.Option("csv", "--format", "-f", help="csv or json"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Filepath to save"),
):
    """Export chart or artist data to CSV or JSON file."""
    filename = output or f"spotify_{type}_{country}.{format}"
    console.print(f"[green]Exporting {type} ({country}) to {filename}...[/green]")

    if format == "csv":
        if type == "daily":
            chart = kworb.get_daily_chart(country=country)
            data = storage.export_chart_to_csv_string(chart)
        elif type == "weekly":
            chart = kworb.get_weekly_chart(country=country)
            data = storage.export_chart_to_csv_string(chart)
        elif type == "artists":
            artists = kworb.get_top_artists(limit=500)
            data = storage.export_artists_to_csv_string(artists)
        elif type == "listeners":
            listeners = kworb.get_top_listeners(limit=500)
            data = storage.export_listeners_to_csv_string(listeners)
        else:
            console.print("[red]Invalid export type[/red]")
            return
        with open(filename, "w", encoding="utf-8") as f:
            f.write(data)
    elif format == "json":
        import json
        if type in ("daily", "weekly"):
            chart = kworb.get_daily_chart(country=country) if type == "daily" else kworb.get_weekly_chart(country=country)
            data = chart.json(indent=2)
        elif type == "artists":
            artists = kworb.get_top_artists(limit=500)
            data = json.dumps([a.dict() for a in artists], indent=2)
        elif type == "listeners":
            listeners = kworb.get_top_listeners(limit=500)
            data = json.dumps([l.dict() for l in listeners], indent=2)
        else:
            console.print("[red]Invalid export type[/red]")
            return
        with open(filename, "w", encoding="utf-8") as f:
            f.write(data)

    console.print(f"[bold green]✔ Saved to {filename}[/bold green]")

@cli.command("african")
def african_leaderboard(
    limit_tracks: int = typer.Option(20, "--tracks", "-t", help="Number of 100M+ tracks to show"),
):
    """View African Artists Streaming Leaderboard & The 100M+ Streams Club."""
    with Progress(SpinnerColumn(), TextColumn("[bold green]Scraping African music streaming stats..."), console=console) as p:
        p.add_task("scrape", total=None)
        artists = african_engine.get_african_artists_live_stats()
        tracks_100m = african_engine.get_all_100m_tracks()

    # Table 1: Superstars Leaderboard
    table_artists = Table(
        title="🌍 Top African Musicians - Spotify Streaming Leaderboard",
        header_style="bold gold1",
    )
    table_artists.add_column("Rank", justify="right", style="cyan", width=6)
    table_artists.add_column("Artist", style="bold white", min_width=18)
    table_artists.add_column("Country", style="white", width=14)
    table_artists.add_column("Total Streams", justify="right", style="bold green")
    table_artists.add_column("Daily Streams", justify="right", style="yellow")
    table_artists.add_column("Songs >=100M", justify="center", style="bold magenta")
    table_artists.add_column("Biggest Hit", style="dim")

    for a in artists:
        table_artists.add_row(
            f"#{a['african_rank']}",
            f"{a['flag']} {a['artist_name']}",
            a['country'],
            f"{a['total_streams']:,} ({format_compact_number(a['total_streams'])})",
            f"{a['daily_streams']:,}",
            str(a['tracks_over_100m']),
            f"{a.get('top_track', '-')} ({format_compact_number(a.get('top_track_streams', 0))})",
        )
    console.print(table_artists)

    # Table 2: The 100M Club
    table_tracks = Table(
        title=f"\n🏆 The African 100M Streams Club ({len(tracks_100m)} tracks total)",
        header_style="bold magenta",
    )
    table_tracks.add_column("Rank", justify="right", style="cyan", width=6)
    table_tracks.add_column("Track Title", style="bold white", min_width=25)
    table_tracks.add_column("Artist", style="bold green", min_width=16)
    table_tracks.add_column("Role", justify="center", width=14)
    table_tracks.add_column("Total Streams", justify="right", style="bold bright_blue")
    table_tracks.add_column("Daily Streams", justify="right", style="yellow")

    for t in tracks_100m[:limit_tracks]:
        role_style = "green" if t["is_lead_artist"] else "dim"
        table_tracks.add_row(
            f"#{t['rank']}",
            t["title"],
            f"{t['flag']} {t['artist']}",
            Text(t["role"], style=role_style),
            f"{t['streams']:,}",
            f"{t['daily_streams']:,}",
        )
    console.print(table_tracks)

@cli.command("african-milestones")
def african_milestones():
    """View Historical Streaming Milestones for African Musicians (First to 100M, 1B, etc.)."""
    milestones = african_engine.get_milestones_info()
    console.print(Panel(
        "[bold gold1]🌟 Historical Spotify Milestones for African Musicians[/bold gold1]\n"
        "Key breakthrough achievements that propelled Afrobeats & African music to global dominance.",
        border_style="gold1",
    ))

    for m in milestones:
        console.print(Panel(
            f"[bold white]{m['track']}[/bold white] — [bold green]{m['artist']}[/bold green] ({m['year']})\n"
            f"[bold yellow]Milestone:[/bold yellow] {m['milestone']}\n\n"
            f"{m['details']}",
            title=f"🏆 {m['badge']}",
            border_style="green",
        ))

@cli.command("spotify-search")
def spotify_search_cmd(
    query: str = typer.Argument(..., help="Search query (e.g. 'Burna Boy' or 'Calm Down')"),
    limit: int = typer.Option(5, "--limit", "-l", help="Number of results"),
):
    """Search official Spotify catalog using your connected Spotify API credentials."""
    with Progress(SpinnerColumn(), TextColumn(f"[bold green]Searching Spotify for '{query}'..."), console=console) as p:
        p.add_task("search", total=None)
        results = spotify.search(query=query, limit=limit)

    artists = results.get("artists", [])
    tracks = results.get("tracks", [])

    if artists:
        t_art = Table(title=f"🎤 Artists Matching '{query}'", header_style="bold gold1")
        t_art.add_column("Artist Name", style="bold white", min_width=20)
        t_art.add_column("Spotify ID", style="cyan")
        t_art.add_column("Spotify URL", style="dim")
        for a in artists:
            t_art.add_row(a["name"], a["id"], a["spotify_url"])
        console.print(t_art)

    if tracks:
        t_trk = Table(title=f"\n🎵 Tracks Matching '{query}'", header_style="bold magenta")
        t_trk.add_column("Track Title", style="bold white", min_width=25)
        t_trk.add_column("Artist(s)", style="green")
        t_trk.add_column("Album", style="dim")
        t_trk.add_column("Release Date", style="yellow")
        t_trk.add_column("Track ID", style="cyan")
        for t in tracks:
            t_trk.add_row(t["name"], t["artist_names"], t["album_name"], str(t["release_date"]), t["id"])
        console.print(t_trk)

@cli.command("chartmasters-artists")
def chartmasters_artists_cmd(
    limit: int = typer.Option(25, "--limit", "-l", help="Number of artists to show"),
    african_only: bool = typer.Option(False, "--african", "-a", help="Show only African superstars"),
):
    """View ChartMasters.org Most Streamed Artists of All Time on Spotify."""
    with Progress(SpinnerColumn(), TextColumn("[bold green]Scraping ChartMasters artists..."), console=console) as p:
        p.add_task("scrape", total=None)
        if african_only:
            artists = chartmasters.get_african_artists()
        else:
            artists = chartmasters.get_most_streamed_artists(limit=limit)

    table = Table(
        title=f"🏆 ChartMasters Most Streamed Artists on Spotify ({len(artists)} displayed)",
        header_style="bold gold1",
        show_lines=False,
    )
    table.add_column("Rank", justify="right", style="cyan", width=6)
    table.add_column("Artist", style="bold white", min_width=24)
    table.add_column("Total Streams", justify="right", style="green")
    table.add_column("Lead Streams", justify="right", style="bright_blue")
    table.add_column("Feat Streams", justify="right", style="yellow")
    table.add_column("1B Tracks", justify="center", style="bold red")
    table.add_column("100M Tracks", justify="center", style="bold green")
    table.add_column("Region", justify="left")

    for a in artists[:limit]:
        table.add_row(
            f"#{a.rank}",
            a.artist,
            f"{a.total_streams:,}",
            f"{a.lead_streams:,}" if a.lead_streams else "-",
            f"{a.feat_streams:,}" if a.feat_streams else "-",
            str(a.tracks_over_1b) if a.tracks_over_1b is not None else "-",
            str(a.tracks_over_100m) if a.tracks_over_100m is not None else "-",
            a.country or "Global",
        )
    console.print(table)


@cli.command("chartmasters-songs")
def chartmasters_songs_cmd(
    limit: int = typer.Option(25, "--limit", "-l", help="Number of songs to show"),
    african_only: bool = typer.Option(False, "--african", "-a", help="Show only African songs"),
):
    """View ChartMasters.org Top Streamed Songs of All Time on Spotify (4,000+ tracks)."""
    with Progress(SpinnerColumn(), TextColumn("[bold green]Scraping ChartMasters songs..."), console=console) as p:
        p.add_task("scrape", total=None)
        if african_only:
            songs = chartmasters.get_african_songs()
        else:
            songs = chartmasters.get_most_streamed_songs(limit=limit)

    table = Table(
        title=f"🎵 ChartMasters Top Streamed Songs on Spotify ({len(songs)} displayed)",
        header_style="bold magenta",
        show_lines=False,
    )
    table.add_column("Rank", justify="right", style="cyan", width=6)
    table.add_column("Song Title", style="bold white", min_width=25)
    table.add_column("Artist", style="green", min_width=20)
    table.add_column("All-Time Streams", justify="right", style="bold bright_blue")
    table.add_column("Daily Streams", justify="right", style="yellow")
    table.add_column("Year", justify="center", style="dim")
    table.add_column("Milestone", justify="center")

    for s in songs[:limit]:
        badge = "💎 1B Club" if s.is_over_1b else "⭐ 100M Club" if s.is_over_100m else ""
        table.add_row(
            f"#{s.rank}",
            s.song,
            s.artist,
            f"{s.streams:,}",
            f"+{s.daily_streams:,}" if s.daily_streams else "-",
            str(s.release_year) if s.release_year else "-",
            badge,
        )
    console.print(table)


@cli.command("db-stats")
def db_stats_cmd():
    """View SQLite database status, table record counts, and storage metrics."""
    stats = storage.get_db_stats()
    counts = stats.get("counts", {})

    table = Table(title="🗄️ SpotKworb SQLite Database Statistics", header_style="bold cyan")
    table.add_column("Metric / Table", style="bold white", min_width=25)
    table.add_column("Value / Record Count", justify="right", style="green")

    table.add_row("Database Engine", stats.get("database_engine", "SQLite 3"))
    table.add_row("Database File Path", stats.get("database_file", ""))
    table.add_row("Database File Size", f"{stats.get('database_size_mb', 0)} MB")
    table.add_row("Total Streams in DB", f"{stats.get('total_streams_tracked', 0):,}")
    table.add_row("Artists Stored", f"{counts.get('artists', 0):,}")
    table.add_row("Tracks Stored", f"{counts.get('tracks', 0):,}")
    table.add_row("Songs ≥ 100M Streams", f"{counts.get('tracks_over_100m', 0):,}")
    table.add_row("Songs ≥ 1B Streams", f"{counts.get('tracks_over_1b', 0):,}")
    table.add_row("Historical Milestones", f"{counts.get('historical_milestones', 0):,}")
    table.add_row("Chart Snapshots (Time-Series)", f"{counts.get('chart_snapshots', 0):,}")
    table.add_row("Artist Snapshots", f"{counts.get('artist_snapshots', 0):,}")

    console.print(table)


@cli.command("db-sync")
def db_sync_cmd(
    sync_cm: bool = typer.Option(True, "--chartmasters/--no-chartmasters", help="Sync ChartMasters top 100"),
):
    """Sync live Spotify catalog, Kworb track tallies, and ChartMasters into SQLite."""
    with Progress(SpinnerColumn(), TextColumn("[bold green]Syncing data into SQLite database..."), console=console) as p:
        p.add_task("sync", total=None)
        res = run_full_db_sync(
            storage=storage,
            kworb=kworb,
            spotify=spotify,
            african_engine=african_engine,
            chartmasters=chartmasters,
            sync_chartmasters=sync_cm,
        )

    console.print(Panel(
        f"[bold green]✔ Database Sync Completed Successfully![/bold green]\n\n"
        f"• Artists Synced: [bold white]{res.get('synced_artists')}[/bold white]\n"
        f"• Tracks Synced: [bold white]{res.get('synced_tracks')}[/bold white]\n"
        f"• Total Records: [bold white]{res.get('total_records_updated')}[/bold white]\n"
        f"• Duration: [bold yellow]{res.get('duration_seconds')}s[/bold yellow]",
        title="🗄️ Database Sync Result",
        border_style="green",
    ))


@cli.command("db-tracks")
def db_tracks_cmd(
    over_100m: bool = typer.Option(False, "--100m", help="Filter tracks with ≥ 100M streams"),
    over_1b: bool = typer.Option(False, "--1b", help="Filter tracks with ≥ 1B streams"),
    african_only: bool = typer.Option(False, "--african", "-a", help="Filter African artists"),
    search: Optional[str] = typer.Option(None, "--search", "-s", help="Search title or artist"),
    limit: int = typer.Option(25, "--limit", "-l", help="Number of tracks"),
):
    """Query tracks directly from the SQLite database."""
    tracks = storage.get_tracks(
        is_over_100m=True if over_100m else None,
        is_over_1b=True if over_1b else None,
        is_african=True if african_only else None,
        search=search,
        limit=limit,
    )

    table = Table(
        title=f"🗄️ SQLite Stored Tracks ({len(tracks)} displayed)",
        header_style="bold gold1",
        show_lines=False,
    )
    table.add_column("Track Title", style="bold white", min_width=25)
    table.add_column("Artist", style="green", min_width=20)
    table.add_column("Total Streams", justify="right", style="bold bright_blue")
    table.add_column("Role", justify="center")
    table.add_column("100M Status", justify="center")

    for t in tracks:
        badge = "💎 1B Club" if t.get("is_over_1b") else "⭐ 100M Club" if t.get("is_over_100m") else "-"
        role = "Lead" if t.get("is_lead") else "Featured"
        table.add_row(
            t["title"],
            t.get("artist_name") or "Unknown",
            f"{t.get('total_streams', 0):,}",
            role,
            badge,
        )
    console.print(table)


@cli.command("compare")
def compare_cmd(
    artists: str = typer.Argument("Wizkid,Burna Boy,Davido", help="Comma-separated artist names or IDs (e.g. 'Wizkid,Burna Boy,Davido')"),
):
    """Real-time head-to-head tally comparison: stream gap, daily velocity, market share, and 100M/1B tracks."""
    artist_list = [a.strip() for a in artists.split(",") if a.strip()]
    data = comparator.compare_artists(artist_list)

    if data.get("error"):
        console.print(f"[bold red]{data['error']}[/bold red]")
        return

    # Title & collective summary panel
    gap = data.get("gap_analysis")
    gap_text = ""
    if gap:
        catchup_str = f" | Catch-up in ~{gap['projected_catchup_days']} days" if gap.get("projected_catchup_days") else ""
        gap_text = f"\n[bold yellow]🏆 Leader:[/bold yellow] [bold white]{gap['leader_name']}[/bold white] (+{gap['stream_gap_formatted']} streams ahead of {gap['runner_up_name']})\n[bold magenta]⚡ Velocity:[/bold magenta] {gap['velocity_status']}{catchup_str}"

    console.print(Panel(
        f"[bold white]{data.get('comparison_title', 'Matchup')}[/bold white]\n"
        f"[bold cyan]Collective Streams:[/bold cyan] [bold green]{data['collective_total_streams']:,}[/bold green]  |  "
        f"[bold cyan]Collective Daily:[/bold cyan] [bold bright_green]+{data['collective_daily_streams']:,} / day[/bold bright_green]"
        f"{gap_text}",
        title="⚔️ Head-to-Head Spotify Streaming Tally",
        border_style="magenta",
    ))

    # Tale of the tape table
    table = Table(
        title=f"📊 Tale of the Tape: {data.get('comparison_title')}",
        header_style="bold gold1",
        show_lines=True,
    )
    table.add_column("Rank", justify="center", style="bold white", width=6)
    table.add_column("Artist", style="bold white", min_width=18)
    table.add_column("Country", justify="center", width=14)
    table.add_column("Total Streams", justify="right", style="bold bright_blue")
    table.add_column("Share %", justify="right", style="cyan")
    table.add_column("Daily Gain", justify="right", style="green")
    table.add_column("100M Tracks", justify="center", style="yellow")
    table.add_column("1B Tracks", justify="center", style="red")
    table.add_column("Est. Royalty Payout", justify="right", style="bright_green")

    for a in data["artists"]:
        rank_str = f"👑 #{a['rank']}" if a['rank'] == 1 else f"#{a['rank']}"
        table.add_row(
            rank_str,
            f"{a['flag']} {a['name']}",
            f"{a['country']}",
            f"{a['total_streams']:,}",
            f"{a['share_percentage']}%",
            f"+{a['daily_streams']:,}",
            f"{a['tracks_over_100m']}",
            f"{a['tracks_over_1b']}",
            a["estimated_payout_usd"],
        )
    console.print(table)

    # Top track showdown
    all_tracks = []
    for a in data["artists"]:
        for t in a.get("top_tracks", []):
            all_tracks.append({**t, "artist": a["name"]})
    all_tracks.sort(key=lambda x: x["total_streams"], reverse=True)

    tracks_table = Table(
        title="🔥 Top Tracks Showdown",
        header_style="bold cyan",
        show_lines=False,
    )
    tracks_table.add_column("#", justify="center", width=4)
    tracks_table.add_column("Song Title", style="bold white", min_width=24)
    tracks_table.add_column("Artist", style="bold green", min_width=16)
    tracks_table.add_column("Total Streams", justify="right", style="bold bright_blue")
    tracks_table.add_column("Daily Streams", justify="right", style="green")
    tracks_table.add_column("Milestone Status", justify="center")

    for idx, t in enumerate(all_tracks[:10], start=1):
        status = "💎 1B Club" if t.get("is_over_1b") else "⭐ 100M Club" if t.get("is_over_100m") else "-"
        tracks_table.add_row(
            f"#{idx}",
            t["title"],
            t["artist"],
            f"{t['total_streams']:,}",
            f"+{t['daily_streams']:,}" if t.get("daily_streams") else "-",
            status,
        )
    console.print(tracks_table)


@cli.command("firebase-stats")
def firebase_stats_cmd():
    """View Google Cloud Firestore connection, collections, and synchronization status."""
    try:
        stats = fb_sync.get_firestore_stats()
        meta = stats.get("metadata", {})

        console.print(Panel(
            f"[bold cyan]Project ID:[/bold cyan] [bold green]{stats['project_id']}[/bold green]\n"
            f"[bold cyan]Last Synced:[/bold cyan] [bold white]{meta.get('last_synced_at', 'Never')}[/bold white]\n"
            f"[bold cyan]Engine:[/bold cyan] {meta.get('engine', 'SpotKworb Firebase Sync')}\n"
            f"[bold cyan]Synced Counts:[/bold cyan] [bold yellow]Artists: {meta.get('artists_count', 0)}[/bold yellow] | "
            f"[bold bright_blue]Tracks: {meta.get('tracks_count', 0)}[/bold bright_blue] | "
            f"[bold red]Billions Club: {meta.get('billions_count', 0)}[/bold red] | "
            f"[bold magenta]Milestones: {meta.get('milestones_count', 0)}[/bold magenta]",
            title="🔥 Cloud Firestore Status",
            border_style="gold1",
        ))
    except Exception as e:
        console.print(f"[bold red]Firestore stats error:[/bold red] {e}")


@cli.command("firebase-sync")
def firebase_sync_cmd(
    tracks: int = typer.Option(500, "--tracks", "-t", help="Number of tracks to sync to Firestore"),
):
    """Sync artists, tracks, milestones, and billions club directly to Google Cloud Firestore."""
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
    ) as progress:
        progress.add_task(description="Syncing catalog to Cloud Firestore (omoope-e814f)...", total=None)
        res = fb_sync.sync_all(track_limit=tracks)

    console.print(Panel(
        f"[bold green]✓ Cloud Firestore Synchronization Complete![/bold green]\n"
        f"[bold cyan]Target Project:[/bold cyan] {res['project_id']}\n"
        f"[bold yellow]Artists Synced:[/bold yellow] {res['artists']} documents\n"
        f"[bold bright_blue]Tracks Synced:[/bold bright_blue] {res['tracks']} documents\n"
        f"[bold red]Billions Club Synced:[/bold red] {res['billions_club']} documents\n"
        f"[bold magenta]Milestones Synced:[/bold magenta] {res['milestones']} documents\n"
        f"[bold white]Console:[/bold white] https://console.firebase.google.com/project/{res['project_id']}/firestore",
        title="🔥 Firebase Sync Result",
        border_style="green",
    ))


@cli.command("calculator")
def calculator_cmd(
    streams: int = typer.Argument(100000000, help="Number of streams to estimate royalties for"),
    currency: str = typer.Option("USD", "--currency", "-c", help="Currency code: USD, EUR, GBP, NGN, ZAR, GHS"),
):
    """Interactive Spotify Royalty & Payout Calculator (gross royalties, rights splits)."""
    calc = SpotifyRoyaltyCalculator.calculate(streams=streams, currency=currency)

    console.print(Panel(
        f"[bold white]Streaming Volume:[/bold white] [bold cyan]{streams:,} streams[/bold cyan]\n"
        f"[bold green]Estimated Payout (Average):[/bold green] [bold bright_green]{calc['formatted_avg']}[/bold bright_green]\n"
        f"[bold yellow]Payout Range:[/bold yellow] {calc['formatted_range']}\n"
        f"[bold bright_blue]Effective Rate:[/bold bright_blue] {calc['effective_rate_per_stream']} / stream\n\n"
        f"[bold cyan]Master Recording Share (75%):[/bold cyan] {calc['master_rights_payout']}\n"
        f"[bold magenta]Publishing Rights Share (25%):[/bold magenta] {calc['publishing_rights_payout']}",
        title="💰 Spotify Royalty Calculator",
        border_style="green",
    ))


@cli.command("african-albums")
def african_albums_cmd():
    """View all-time most streamed African albums in Spotify history."""
    table = Table(
        title="💿 Most Streamed African Albums of All Time",
        header_style="bold gold1",
        show_lines=True,
    )
    table.add_column("Rank", justify="center", style="bold white", width=6)
    table.add_column("Album Title", style="bold white", min_width=24)
    table.add_column("Artist", style="bold green", min_width=16)
    table.add_column("Year", justify="center", width=6)
    table.add_column("Total Streams", justify="right", style="bold bright_blue")
    table.add_column("Tracks", justify="center", width=8)
    table.add_column("Historic Record / Milestone", style="magenta")

    for a in ALL_TIME_AFRICAN_ALBUMS:
        rank_str = f"👑 #{a['rank']}" if a['rank'] == 1 else f"#{a['rank']}"
        table.add_row(
            rank_str,
            a["title"],
            f"{a['flag']} {a['artist']}",
            str(a["release_year"]),
            f"{a['total_streams']:,}",
            str(a["track_count"]),
            a["record"],
        )
    console.print(table)


@cli.command("milestone-radar")
def milestone_radar_cmd(
    target: str = typer.Option("1b", "--target", "-t", help="Milestone target: 1b, 500m, 100m, or all"),
    limit: int = typer.Option(15, "--limit", "-l", help="Number of tracks to show"),
):
    """View songs approaching 1B, 500M, or 100M streams with estimated days remaining."""
    radar = milestone_radar.get_radar()
    
    if target in ("1b", "all"):
        table1b = Table(
            title=f"⏳ Milestone Radar: Songs Approaching 1 Billion Streams ({radar['summary']['approaching_1b_count']} detected)",
            header_style="bold red",
            show_lines=False,
        )
        table1b.add_column("Track", style="bold white", min_width=24)
        table1b.add_column("Artist", style="bold green", min_width=16)
        table1b.add_column("Current Streams", justify="right", style="bright_blue")
        table1b.add_column("Gap to 1B", justify="right", style="yellow")
        table1b.add_column("Daily Velocity", justify="right", style="cyan")
        table1b.add_column("Progress", justify="center", style="magenta")
        table1b.add_column("Est. Days Left", justify="center", style="bold yellow")
        table1b.add_column("Projected", justify="center", style="dim")

        for t in radar["approaching_1b"][:limit]:
            table1b.add_row(
                t["title"],
                t["artist"],
                f"{t['total_streams']:,}",
                f"{t['gap']:,}",
                f"+{t['daily_streams']:,}/day",
                f"{t['progress_pct']}%",
                f"~{t['days_remaining']:,} days",
                t["projected_date"],
            )
        console.print(table1b)

    if target in ("100m", "all"):
        table100m = Table(
            title=f"🎯 Milestone Radar: Songs Approaching 100 Million Streams ({radar['summary']['approaching_100m_count']} detected)",
            header_style="bold gold1",
            show_lines=False,
        )
        table100m.add_column("Track", style="bold white", min_width=24)
        table100m.add_column("Artist", style="bold green", min_width=16)
        table100m.add_column("Current Streams", justify="right", style="bright_blue")
        table100m.add_column("Gap to 100M", justify="right", style="yellow")
        table100m.add_column("Daily Velocity", justify="right", style="cyan")
        table100m.add_column("Est. Days Left", justify="center", style="bold green")

        for t in radar["approaching_100m"][:limit]:
            table100m.add_row(
                t["title"],
                t["artist"],
                f"{t['total_streams']:,}",
                f"{t['gap']:,}",
                f"+{t['daily_streams']:,}/day",
                f"~{t['days_remaining']:,} days",
            )
        console.print(table100m)


@cli.command("fastest-1b")
def fastest_1b_cmd():
    """View all-time fastest songs to reach 1 Billion Spotify streams."""
    table = Table(
        title="⚡ Hall of Fame: Fastest Songs in Spotify History to Reach 1 Billion Streams",
        header_style="bold magenta",
        show_lines=True,
    )
    table.add_column("Rank", justify="center", style="bold white", width=6)
    table.add_column("Song Title", style="bold white", min_width=22)
    table.add_column("Artist", style="bold green", min_width=20)
    table.add_column("Days to 1B", justify="center", style="bold yellow", width=12)
    table.add_column("Milestone Date", justify="center", style="dim", width=14)
    table.add_column("Record / Achievement", style="cyan")

    for f in FASTEST_TO_ONE_BILLION:
        table.add_row(
            f"#{f['rank']}",
            f['title'],
            f['artist'],
            f"{f['days']} days",
            f['milestone_date'],
            f['record'],
        )
    console.print(table)


@cli.command("compare-songs")
def compare_songs_cmd(
    song1: str = typer.Argument("Calm Down", help="Title or query for first song"),
    song2: str = typer.Argument("Water", help="Title or query for second song"),
):
    """Head-to-head comparison between two songs: streams, daily streams, and payouts."""
    res = milestone_radar.compare_songs(song1, song2)
    if "error" in res:
        console.print(f"[bold red]Error:[/bold red] {res['error']}")
        return

    s1 = res["song1"]
    s2 = res["song2"]
    analysis = res["analysis"]

    console.print(Panel(
        f"[bold white]{s1['title']} ({s1['artist_name']})[/bold white]\n"
        f"• Total Streams: [bold bright_blue]{s1['total_streams']:,}[/bold bright_blue] ({s1['milestone']})\n"
        f"• Daily Velocity: [bold cyan]+{s1['daily_streams']:,} streams/day[/bold cyan]\n"
        f"• Lifetime Payout: [bold green]${s1['payout_usd']:,}[/bold green] (₦{s1['payout_ngn']:,})\n\n"
        f"[bold white]{s2['title']} ({s2['artist_name']})[/bold white]\n"
        f"• Total Streams: [bold bright_blue]{s2['total_streams']:,}[/bold bright_blue] ({s2['milestone']})\n"
        f"• Daily Velocity: [bold cyan]+{s2['daily_streams']:,} streams/day[/bold cyan]\n"
        f"• Lifetime Payout: [bold green]${s2['payout_usd']:,}[/bold green] (₦{s2['payout_ngn']:,})\n\n"
        f"[bold yellow]Analysis & Forecast:[/bold yellow]\n"
        f"• Leader: [bold white]{analysis['leader_title']}[/bold white] leads by [bold yellow]{analysis['gap_streams']:,} streams[/bold yellow]\n"
        f"• Velocity Diff: [bold cyan]+{analysis['daily_velocity_diff']:,} streams/day[/bold cyan] favoring {analysis['faster_song']}\n"
        f"• Forecast: [bold magenta]{analysis['overtake_forecast']}[/bold magenta]",
        title=f"⚔️ Song Matchup: {res['comparison_title']}",
        border_style="purple",
    ))


@cli.command("seo-keywords")
def seo_keywords_cmd():
    """View Google Ads verified search demand metrics for all high-intent streaming keywords."""
    table = Table(
        title="📈 Google Search Demand & SEO Keyword Intelligence (Google Ads Planner)",
        header_style="bold cyan",
        show_lines=True,
    )
    table.add_column("Category", style="dim", width=20)
    table.add_column("Target Search Query", style="bold white", min_width=30)
    table.add_column("Monthly Searches", justify="right", style="bold bright_green")
    table.add_column("Competition", justify="center", style="yellow")
    table.add_column("Top CPC", justify="right", style="cyan")
    table.add_column("Search Intent", style="dim")

    for k in SEO_KEYWORD_DEMAND_DATA:
        table.add_row(
            k["category"],
            k["query"],
            f"{k['monthly_searches']:,}/mo",
            k["competition"],
            k["cpc"],
            k["intent"],
        )
    console.print(table)


@cli.command("compare-albums")
def compare_albums_cmd(
    album1: str = typer.Argument("Raves & Roses", help="Title or query for first album"),
    album2: str = typer.Argument("Made In Lagos", help="Title or query for second album"),
):
    """Head-to-head comparison between two albums: total streams, avg per track, and payouts."""
    res = comparator.compare_albums(album1, album2)
    if "error" in res:
        console.print(f"[bold red]Error:[/bold red] {res['error']}")
        return

    a1 = res["album1"]
    a2 = res["album2"]
    analysis = res["analysis"]

    console.print(Panel(
        f"[bold white]{a1['title']}[/bold white] by [bold green]{a1['flag']} {a1['artist']}[/bold green] ({a1['release_year']})\n"
        f"• Total Streams: [bold bright_blue]{a1['total_streams']:,}[/bold bright_blue]\n"
        f"• Track Count: {a1['track_count']} songs (Avg: [bold yellow]{a1['avg_streams_per_track']:,}/track[/bold yellow])\n"
        f"• Lifetime Payout: [bold green]${a1['payout_usd']:,}[/bold green]\n"
        f"• Record: {a1['record']}\n\n"
        f"[bold white]{a2['title']}[/bold white] by [bold green]{a2['flag']} {a2['artist']}[/bold green] ({a2['release_year']})\n"
        f"• Total Streams: [bold bright_blue]{a2['total_streams']:,}[/bold bright_blue]\n"
        f"• Track Count: {a2['track_count']} songs (Avg: [bold yellow]{a2['avg_streams_per_track']:,}/track[/bold yellow])\n"
        f"• Lifetime Payout: [bold green]${a2['payout_usd']:,}[/bold green]\n"
        f"• Record: {a2['record']}\n\n"
        f"[bold yellow]Analysis:[/bold yellow]\n"
        f"• Leader: [bold white]{analysis['leader_title']}[/bold white] leads by [bold yellow]{analysis['gap_streams_formatted']} streams[/bold yellow]\n"
        f"• Per Track Delta: [bold cyan]{analysis['avg_per_track_diff']:,} streams/track difference[/bold cyan]",
        title=f"💿 Album Matchup: {res['comparison_title']}",
        border_style="gold1",
    ))


@cli.command("audiomack-charts")
def audiomack_charts_cmd(
    limit: int = typer.Option(10, "--limit", "-l", help="Number of tracks to show"),
):
    """View real-time Audiomack Top Songs chart."""
    charts = audiomack.get_top_charts(limit=limit)
    table = Table(
        title="🔥 Audiomack Official Top Songs Chart",
        header_style="bold gold1",
        show_lines=False,
    )
    table.add_column("Rank", justify="center", style="bold white", width=6)
    table.add_column("Track Title", style="bold white", min_width=24)
    table.add_column("Artist Name", style="bold yellow", min_width=20)
    table.add_column("Uploader", style="dim", min_width=16)
    table.add_column("Audiomack Link", style="cyan")

    for s in charts:
        table.add_row(
            f"#{s['rank']}",
            s['title'],
            s['artist'],
            s['uploader'] or "-",
            s['url'],
        )
    console.print(table)


@cli.command("audiomack-artists")
def audiomack_artists_cmd():
    """View all-time playcounts for African music superstars on Audiomack."""
    artists = audiomack.get_african_artists_plays()
    table = Table(
        title="🏆 Audiomack African Superstars All-Time Playcounts",
        header_style="bold yellow",
        show_lines=True,
    )
    table.add_column("Rank", justify="center", style="bold white", width=6)
    table.add_column("Artist", style="bold white", min_width=18)
    table.add_column("Country", justify="center", width=12)
    table.add_column("Audiomack Total Plays", justify="right", style="bold bright_green")
    table.add_column("Followers", justify="right", style="yellow")
    table.add_column("Boomplay Milestone", justify="right", style="magenta")

    for a in artists:
        rank_str = f"👑 #{a['rank']}" if a['rank'] == 1 else f"#{a['rank']}"
        table.add_row(
            rank_str,
            a['name'],
            f"{a['flag']} {a['country']}",
            f"{a['audiomack_plays']:,}",
            f"{a['followers']:,}" if a['followers'] else "-",
            f"{a['boomplay_milestone']:,} streams",
        )
    console.print(table)


@cli.command("cross-platform")
def cross_platform_cmd():
    """Unified Cross-Platform African Streaming Dominance Leaderboard (Spotify vs. Audiomack vs. Boomplay)."""
    db_artists = storage.get_artists(is_african=True, limit=50)
    data = audiomack.get_cross_platform_leaderboard(spotify_artists_data=db_artists)

    table = Table(
        title="🌍 Unified Cross-Platform African Streaming Leaderboard",
        header_style="bold cyan",
        show_lines=True,
    )
    table.add_column("Rank", justify="center", style="bold white", width=6)
    table.add_column("Artist", style="bold white", min_width=16)
    table.add_column("Total Combined", justify="right", style="bold bright_blue")
    table.add_column("Spotify Streams", justify="right", style="green")
    table.add_column("Audiomack Plays", justify="right", style="yellow")
    table.add_column("Boomplay Milestone", justify="right", style="magenta")
    table.add_column("Platform Dominance", justify="center", style="bold white")

    for a in data:
        rank_str = f"👑 #{a['overall_rank']}" if a['overall_rank'] == 1 else f"#{a['overall_rank']}"
        table.add_row(
            rank_str,
            f"{a['flag']} {a['name']}",
            f"{a['total_combined_streams']:,}",
            f"{a['spotify_streams']:,}",
            f"{a['audiomack_plays']:,}",
            f"{a['boomplay_milestone']:,}",
            a['dominant_platform'],
        )
    console.print(table)


@cli.command("youtube-artist")
def youtube_artist_cmd(
    artist: str = typer.Argument("Burna Boy", help="Artist name or handle")
):
    """Fetches official YouTube statistics for an artist (Total Videos, Total Views, Subscribers)."""
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        progress.add_task(f"Fetching YouTube data for {artist}...", total=None)
        data = youtube.get_artist_channel_stats(artist)

    console.print(
        Panel(
            f"[bold cyan]Channel Title:[/bold cyan] {data['channel_title']}\n"
            f"[bold green]Handle:[/bold green] {data.get('handle', 'N/A')}\n"
            f"[bold red]Total Music Videos / Uploads:[/bold red] [bold white]{data['video_count']:,}[/bold white]\n"
            f"[bold magenta]Total Channel Views:[/bold magenta] [bold yellow]{data['view_count']:,}[/bold yellow]\n"
            f"[bold blue]Subscribers:[/bold blue] [bold white]{data['subscriber_count']:,}[/bold white]\n"
            f"[bold white]Avg Views / Video:[/bold white] [bold cyan]{data['avg_views_per_video']:,}[/bold cyan]\n"
            f"[bold white]Channel URL:[/bold white] {data['youtube_url']}",
            title=f"▶ YouTube Stats: {data['artist_name']}",
            border_style="red",
        )
    )


@cli.command("youtube-videos")
def youtube_videos_cmd(
    artist: str = typer.Argument("Burna Boy", help="Artist name"),
    limit: int = typer.Option(10, "--limit", "-l", help="Number of top music videos to display")
):
    """Fetches top-performing music videos with views, likes, comments, and milestones."""
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        progress.add_task(f"Fetching top music videos for {artist}...", total=None)
        videos = youtube.get_artist_top_videos(artist, max_results=limit)

    table = Table(
        title=f"🎬 Top Official Music Videos for {artist}",
        header_style="bold red",
        show_lines=True,
    )
    table.add_column("Rank", justify="center", style="bold white", width=6)
    table.add_column("Video Title", style="bold white", min_width=30)
    table.add_column("Views", justify="right", style="bold yellow")
    table.add_column("Likes", justify="right", style="green")
    table.add_column("Milestone Badge", justify="center", style="bold magenta")
    table.add_column("YouTube Link", style="blue")

    for idx, v in enumerate(videos, start=1):
        likes_str = f"{v['like_count']:,}" if v.get("like_count") is not None else "Hidden"
        table.add_row(
            f"#{idx}",
            v["title"],
            f"{v['view_count']:,}",
            likes_str,
            v["milestone_badge"],
            v["youtube_url"],
        )
    console.print(table)


@cli.command("youtube-compare")
def youtube_compare_cmd(
    artist1: str = typer.Argument("Wizkid", help="First artist"),
    artist2: str = typer.Argument("Burna Boy", help="Second artist"),
):
    """Head-to-head YouTube battle: Compare Total Music Videos, Views, and Subscribers."""
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        progress.add_task(f"Comparing {artist1} vs {artist2} on YouTube...", total=None)
        cmp = youtube.compare_artists_youtube(artist1, artist2)

    a1 = cmp["artist1"]
    a2 = cmp["artist2"]
    d = cmp["deltas"]

    table = Table(
        title=f"⚔️ YouTube Head-to-Head: {a1['artist_name']} vs {a2['artist_name']}",
        header_style="bold cyan",
        show_lines=True,
    )
    table.add_column("Metric", style="bold white")
    table.add_column(f"{a1['artist_name']}", justify="right", style="bold yellow")
    table.add_column(f"{a2['artist_name']}", justify="right", style="bold green")
    table.add_column("Leader / Advantage", justify="center", style="bold magenta")

    table.add_row(
        "Total Music Videos",
        f"{a1['video_count']:,}",
        f"{a2['video_count']:,}",
        f"{d['video_leader']} (+{d['video_difference']:,} videos)",
    )
    table.add_row(
        "Total Channel Views",
        f"{a1['view_count']:,}",
        f"{a2['view_count']:,}",
        f"{d['view_leader']} (+{d['view_difference']:,} views)",
    )
    table.add_row(
        "Subscribers",
        f"{a1['subscriber_count']:,}",
        f"{a2['subscriber_count']:,}",
        f"{d['sub_leader']} (+{d['sub_difference']:,} subs)",
    )
    table.add_row(
        "Average Views / Video",
        f"{a1['avg_views_per_video']:,}",
        f"{a2['avg_views_per_video']:,}",
        f"{a1['artist_name'] if a1['avg_views_per_video'] > a2['avg_views_per_video'] else a2['artist_name']}",
    )
    console.print(table)


@cli.command("youtube-leaderboard")
def youtube_leaderboard_cmd():
    """Live African YouTube Streaming Leaderboard ranked by all-time video views."""
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        progress.add_task("Fetching African YouTube leaderboard...", total=None)
        data = youtube.get_african_youtube_leaderboard()

    table = Table(
        title="▶ African YouTube Streaming Leaderboard",
        header_style="bold red",
        show_lines=True,
    )
    table.add_column("Rank", justify="center", style="bold white", width=6)
    table.add_column("Artist", style="bold white", min_width=18)
    table.add_column("Total Videos", justify="right", style="bold white")
    table.add_column("Total YouTube Views", justify="right", style="bold yellow")
    table.add_column("Subscribers", justify="right", style="green")
    table.add_column("Avg Views / Video", justify="right", style="cyan")

    for a in data:
        rank_str = f"👑 #{a['rank']}" if a['rank'] == 1 else f"#{a['rank']}"
        table.add_row(
            rank_str,
            f"{a['flag']} {a['artist_name']}",
            f"{a['video_count']:,}",
            f"{a['view_count']:,}",
            f"{a['subscriber_count']:,}",
            f"{a['avg_views_per_video']:,}",
        )
    console.print(table)


@cli.command("cross-platform-all")
def cross_platform_all_cmd():
    """Unified 4-Platform Dominance Leaderboard: Spotify + YouTube + Audiomack + Boomplay."""
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        progress.add_task("Calculating unified cross-platform rankings...", total=None)
        data = youtube.get_unified_cross_platform_leaderboard()

    table = Table(
        title="🌐 Unified Cross-Platform Music Dominance (Spotify + YouTube + Audiomack + Boomplay)",
        header_style="bold cyan",
        show_lines=True,
    )
    table.add_column("Rank", justify="center", style="bold white", width=6)
    table.add_column("Artist", style="bold white", min_width=16)
    table.add_column("Combined Digital Reach", justify="right", style="bold bright_blue")
    table.add_column("Spotify Streams", justify="right", style="green")
    table.add_column("YouTube Views", justify="right", style="red")
    table.add_column("Audiomack Plays", justify="right", style="yellow")
    table.add_column("Boomplay", justify="right", style="magenta")

    for a in data:
        rank_str = f"👑 #{a['rank']}" if a['rank'] == 1 else f"#{a['rank']}"
        table.add_row(
            rank_str,
            f"{a['flag']} {a['artist_name']}",
            f"{a['total_combined_digital']:,}",
            f"{a['spotify_streams']:,}",
            f"{a['youtube_views']:,}",
            f"{a['audiomack_plays']:,}",
            f"{a['boomplay_streams']:,}",
        )
    console.print(table)


if __name__ == "__main__":
    cli()


