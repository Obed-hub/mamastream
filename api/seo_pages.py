"""
Server-Rendered SEO Pages, Programmatic /artist/{slug} Pages, /sitemap.xml & /robots.txt
Designed for fast Google indexing and organic traffic on https://mama.stream.
"""
import html as html_lib
import re
import time
import urllib.parse
from collections import OrderedDict
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from scraper.storage import StorageEngine

router = APIRouter()
_storage = StorageEngine()


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s or "artist"


def _fmt_num(val: Any) -> str:
    try:
        return f"{int(val or 0):,}"
    except Exception:
        return "0"


def _fmt_compact(val: Any) -> str:
    try:
        n = float(val or 0)
    except Exception:
        return "0"
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return f"{int(n):,}"


def _render_shell(
    *,
    title: str,
    description: str,
    canonical_path: str,
    h1: str,
    subtitle: str,
    body_html: str,
    schema_json: str = "",
    app_cta_hash: str = "#grid",
) -> str:
    esc_title = html_lib.escape(title)
    esc_desc = html_lib.escape(description)
    canonical_url = f"https://mama.stream{canonical_path}"
    schema_block = (
        f'<script type="application/ld+json">{schema_json}</script>'
        if schema_json
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-M4R5J1FNQQ"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'G-M4R5J1FNQQ');
  </script>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc_title}</title>
  <meta name="description" content="{esc_desc}">
  <link rel="canonical" href="{canonical_url}">
  <link rel="shortcut icon" href="https://mama.stream/favicon.ico">
  <link rel="icon" type="image/png" sizes="48x48" href="https://mama.stream/static/favicon-48.png">
  <link rel="icon" type="image/png" sizes="96x96" href="https://mama.stream/static/favicon-96.png">
  <link rel="icon" type="image/png" sizes="512x512" href="https://mama.stream/static/logo.png">
  <link rel="icon" type="image/svg+xml" href="/static/favicon.svg">
  <link rel="apple-touch-icon" href="https://mama.stream/static/logo.png">
  <meta property="og:title" content="{esc_title}">
  <meta property="og:description" content="{esc_desc}">
  <meta property="og:url" content="{canonical_url}">
  <meta property="og:site_name" content="mama.stream">
  <meta property="og:image" content="https://mama.stream/static/logo.png">
  <meta property="og:type" content="website">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc_title}">
  <meta name="twitter:description" content="{esc_desc}">
  <meta name="twitter:image" content="https://mama.stream/static/logo.png">
  <script type="application/ld+json">{{"@context":"https://schema.org","@type":"Organization","name":"mama.stream","url":"https://mama.stream","logo":"https://mama.stream/static/logo.png"}}</script>
  {schema_block}
  <style>
    :root {{
      --bg: #0b0f17;
      --surface: #121826;
      --card: #182032;
      --border: rgba(255,255,255,0.09);
      --text: #f8fafc;
      --muted: #94a3b8;
      --green: #1ed760;
      --blue: #38bdf8;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.55;
    }}
    a {{ color: var(--green); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .topbar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 14px 24px;
      background: rgba(18,24,38,0.92);
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 20;
      backdrop-filter: blur(10px);
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 10px;
      font-weight: 800;
      font-size: 1.15rem;
      color: #fff;
    }}
    .brand img {{ width: 30px; height: 30px; border-radius: 8px; }}
    .cta-btn {{
      background: var(--green);
      color: #000;
      font-weight: 800;
      font-size: 0.85rem;
      padding: 8px 16px;
      border-radius: 20px;
      white-space: nowrap;
    }}
    .cta-btn:hover {{ text-decoration: none; filter: brightness(1.08); }}
    .container {{ max-width: 1120px; margin: 0 auto; padding: 28px 20px 60px; }}
    .hero {{
      background: linear-gradient(135deg, rgba(30,215,96,0.12), rgba(56,189,248,0.08));
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 28px 24px;
      margin-bottom: 24px;
    }}
    h1 {{ margin: 0 0 8px; font-size: clamp(1.6rem, 3.6vw, 2.5rem); font-weight: 900; letter-spacing: -0.02em; }}
    .subtitle {{ margin: 0; color: var(--muted); font-size: 1rem; }}
    .nav-pills {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin: 18px 0 26px;
    }}
    .nav-pill {{
      background: var(--surface);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 6px 14px;
      border-radius: 20px;
      font-size: 0.82rem;
      font-weight: 600;
    }}
    .nav-pill:hover {{ border-color: var(--green); text-decoration: none; }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 20px;
      margin-bottom: 22px;
      overflow-x: auto;
    }}
    table {{ width: 100%; border-collapse: collapse; min-width: 540px; }}
    th, td {{ padding: 12px 10px; text-align: left; border-bottom: 1px solid var(--border); }}
    th {{ font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }}
    td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    tr:hover td {{ background: rgba(255,255,255,0.025); }}
    .stat-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 12px;
      margin-bottom: 22px;
    }}
    .stat-box {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
    }}
    .stat-label {{ font-size: 0.74rem; text-transform: uppercase; color: var(--muted); font-weight: 700; }}
    .stat-val {{ font-size: 1.45rem; font-weight: 900; margin-top: 4px; color: var(--green); }}
    .calc-box {{
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      margin-bottom: 16px;
    }}
    input[type="number"], input[type="text"] {{
      background: var(--bg);
      color: #fff;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
      font-size: 1rem;
      flex: 1;
      min-width: 220px;
    }}
    footer {{
      border-top: 1px solid var(--border);
      padding: 24px 20px;
      text-align: center;
      color: var(--muted);
      font-size: 0.85rem;
    }}
    .share-hd-btn {{
      background: rgba(56,189,248,0.16);
      color: #38bdf8;
      border: 1px solid rgba(56,189,248,0.4);
      font-weight: 800;
      font-size: 0.85rem;
      padding: 9px 16px;
      border-radius: 20px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      white-space: nowrap;
    }}
    .share-hd-btn:hover {{ background: rgba(56,189,248,0.28); }}
    .hd-modal {{
      display: none;
      position: fixed;
      inset: 0;
      z-index: 999;
      background: rgba(0,0,0,0.82);
      backdrop-filter: blur(8px);
      align-items: center;
      justify-content: center;
      padding: 16px;
    }}
    .hd-modal.open {{ display: flex; }}
    .hd-modal-box {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      max-width: 480px;
      width: 100%;
      padding: 20px;
      text-align: center;
    }}
    .hd-modal-box img {{
      width: 100%;
      border-radius: 12px;
      border: 1px solid var(--border);
      margin: 12px 0 16px;
    }}
    @media (max-width: 640px) {{
      .topbar {{ padding: 10px 14px; flex-wrap: wrap; }}
      .brand {{ font-size: 1rem; }}
      .share-hd-btn, .cta-btn {{ padding: 7px 12px; font-size: 0.78rem; }}
      .container {{ padding: 16px 12px 44px; }}
      .hero {{ padding: 18px 14px; margin-bottom: 16px; }}
      .card {{ padding: 14px; border-radius: 12px; }}
      th, td {{ padding: 9px 6px; font-size: 0.84rem; }}
      .stat-grid {{ grid-template-columns: repeat(2, 1fr); gap: 8px; }}
      .stat-val {{ font-size: 1.15rem; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <a href="/" class="brand">
      <img src="/static/logo.png" alt="mama.stream logo">
      <span>mama<span style="color:var(--green)">.stream</span></span>
    </a>
    <div style="display:flex; align-items:center; gap:8px;">
      <button type="button" class="share-hd-btn" onclick="openHdShareModal()">📤 Share HD Image</button>
      <a href="/{app_cta_hash}" class="cta-btn">Open Live App ↗</a>
    </div>
  </header>

  <main class="container">
    <section class="hero" style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:14px;">
      <div style="flex:1; min-width:240px;">
        <h1>{html_lib.escape(h1)}</h1>
        <p class="subtitle">{html_lib.escape(subtitle)}</p>
      </div>
      <button type="button" class="share-hd-btn" onclick="openHdShareModal()">🖼️ Share as HD Image</button>
    </section>

    <nav class="nav-pills" aria-label="Popular Streaming Charts">
      <a class="nav-pill" href="/spotify-wrapped-2026">🎁 Spotify Wrapped 2026</a>
      <a class="nav-pill" href="/apple-music-wrapped-2026">🍎 Apple Music Replay</a>
      <a class="nav-pill" href="/kworb-alternative">⚡ Kworb Alternative</a>
      <a class="nav-pill" href="/how-to-see-spotify-wrapped">How to See Wrapped</a>
      <a class="nav-pill" href="/most-streamed-songs-on-spotify">Most Streamed Songs</a>
      <a class="nav-pill" href="/spotify-top-artists">Top Artists</a>
      <a class="nav-pill" href="/spotify-monthly-listeners">Monthly Listeners</a>
      <a class="nav-pill" href="/most-streamed-albums-on-spotify">Most Streamed Albums</a>
      <a class="nav-pill" href="/spotify-billions-club">Billions Club</a>
      <a class="nav-pill" href="/spotify-royalty-calculator">Royalty Calculator</a>
      <a class="nav-pill" href="/spotify-stream-counter">Stream Counter</a>
      <a class="nav-pill" href="/spotify-artist-stats">Artist Stats</a>
    </nav>

    {body_html}
  </main>

  <footer>
    <p>&copy; 2026 <a href="/">mama.stream</a> — Real-Time Spotify Streaming Analytics, Billions Club &amp; Royalty Calculator</p>
  </footer>

  <!-- HD Image Share Modal (1200x1200 PNG) -->
  <div id="hd-share-modal" class="hd-modal" onclick="if(event.target===this)this.classList.remove('open')">
    <div class="hd-modal-box">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <strong style="font-size:1.05rem;">Share HD Card (1200×1200 PNG)</strong>
        <button type="button" onclick="document.getElementById('hd-share-modal').classList.remove('open')" style="background:none; border:none; color:#94a3b8; font-size:1.4rem; cursor:pointer;">&times;</button>
      </div>
      <img id="hd-preview-img" alt="HD Share Card Preview">
      <div style="display:flex; gap:10px; justify-content:center; flex-wrap:wrap;">
        <button type="button" class="cta-btn" style="border:none; cursor:pointer;" onclick="nativeShareHdImage()">📤 Share HD Image</button>
        <a id="hd-download-link" class="share-hd-btn" download="mama-stream-hd.png" style="text-decoration:none;">⬇️ Download PNG</a>
        <button type="button" id="hd-copy-btn" class="share-hd-btn" onclick="copyHdPageLink()" style="background:rgba(255,255,255,0.06); color:#e2e8f0; border-color:rgba(255,255,255,0.16);">🔗 Copy Link</button>
      </div>
    </div>
  </div>

  <script>
    let _hdBlob = null;
    let _hdCanvas = null;
    function _wrapLines(ctx, text, maxW) {{
      const words = String(text || '').split(/\\s+/);
      const lines = [];
      let cur = '';
      for (const w of words) {{
        const test = cur ? cur + ' ' + w : w;
        if (ctx.measureText(test).width > maxW && cur) {{
          lines.push(cur);
          cur = w;
        }} else {{
          cur = test;
        }}
      }}
      if (cur) lines.push(cur);
      return lines;
    }}

    async function openHdShareModal() {{
      const W = 1200, H = 1200;
      const canvas = document.createElement('canvas');
      canvas.width = W; canvas.height = H;
      const ctx = canvas.getContext('2d');

      // Background gradient
      const bg = ctx.createLinearGradient(0, 0, W, H);
      bg.addColorStop(0, '#0b0f17');
      bg.addColorStop(0.55, '#11192a');
      bg.addColorStop(1, '#091a14');
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, W, H);

      // Ambient emerald glow
      const glow = ctx.createRadialGradient(950, 220, 30, 950, 220, 480);
      glow.addColorStop(0, 'rgba(30,215,96,0.22)');
      glow.addColorStop(1, 'rgba(30,215,96,0)');
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, W, H);

      // Outer border card
      ctx.strokeStyle = 'rgba(255,255,255,0.12)';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.roundRect(44, 44, W - 88, H - 88, 36);
      ctx.stroke();

      // Top brand badge
      ctx.fillStyle = '#1ed760';
      ctx.beginPath();
      ctx.arc(112, 120, 22, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#ffffff';
      ctx.font = '800 36px system-ui, -apple-system, sans-serif';
      ctx.fillText('mama.stream', 152, 132);

      // Verified LIVE pill
      ctx.fillStyle = 'rgba(30,215,96,0.16)';
      ctx.beginPath();
      ctx.roundRect(W - 300, 94, 212, 48, 24);
      ctx.fill();
      ctx.fillStyle = '#1ed760';
      ctx.font = '800 22px system-ui, sans-serif';
      ctx.fillText('● LIVE ANALYTICS', W - 278, 126);

      // Title & Subtitle from DOM
      const h1Text = document.querySelector('h1')?.textContent?.trim() || 'mama.stream';
      const subText = document.querySelector('.subtitle')?.textContent?.trim() || '';

      ctx.fillStyle = '#ffffff';
      ctx.font = '900 62px system-ui, -apple-system, sans-serif';
      const titleLines = _wrapLines(ctx, h1Text, W - 180).slice(0, 3);
      let y = 260;
      for (const ln of titleLines) {{
        ctx.fillText(ln, 90, y);
        y += 74;
      }}

      ctx.fillStyle = '#94a3b8';
      ctx.font = '600 28px system-ui, -apple-system, sans-serif';
      const subLines = _wrapLines(ctx, subText, W - 180).slice(0, 2);
      y += 12;
      for (const ln of subLines) {{
        ctx.fillText(ln, 90, y);
        y += 40;
      }}

      // Collect up to 4 .stat-box metrics or first 4 table rows
      const boxes = Array.from(document.querySelectorAll('.stat-box')).slice(0, 4).map(b => ({{
        label: b.querySelector('.stat-label')?.textContent?.trim() || '',
        val: b.querySelector('.stat-val')?.textContent?.trim() || ''
      }}));

      if (boxes.length > 0) {{
        const gridY = Math.max(y + 45, 500);
        const boxW = (W - 210) / 2;
        const boxH = 195;
        boxes.forEach((bx, idx) => {{
          const col = idx % 2;
          const row = Math.floor(idx / 2);
          const x0 = 90 + col * (boxW + 30);
          const y0 = gridY + row * (boxH + 26);

          ctx.fillStyle = 'rgba(24,32,50,0.92)';
          ctx.beginPath();
          ctx.roundRect(x0, y0, boxW, boxH, 24);
          ctx.fill();
          ctx.strokeStyle = 'rgba(255,255,255,0.10)';
          ctx.lineWidth = 2;
          ctx.stroke();

          ctx.fillStyle = '#94a3b8';
          ctx.font = '700 22px system-ui, sans-serif';
          ctx.fillText(bx.label.toUpperCase().slice(0, 28), x0 + 28, y0 + 54);

          ctx.fillStyle = idx === 1 ? '#38bdf8' : '#1ed760';
          ctx.font = '900 44px system-ui, sans-serif';
          ctx.fillText(bx.val.slice(0, 20), x0 + 28, y0 + 132);
        }});
      }}

      // Footer URL bar
      ctx.fillStyle = 'rgba(255,255,255,0.06)';
      ctx.fillRect(46, H - 140, W - 92, 94);
      ctx.fillStyle = '#e2e8f0';
      ctx.font = '700 26px system-ui, sans-serif';
      ctx.fillText(window.location.href.replace(/^https?:\\/\\//, '').slice(0, 62), 90, H - 84);

      const dataUrl = canvas.toDataURL('image/png');
      _hdCanvas = canvas;
      document.getElementById('hd-preview-img').src = dataUrl;
      const dl = document.getElementById('hd-download-link');
      dl.href = dataUrl;
      const cleanName = (window.location.pathname.split('/').filter(Boolean).pop() || 'mama-stream') + '-hd.png';
      dl.download = cleanName;
      _hdBlob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
      document.getElementById('hd-share-modal').classList.add('open');
    }}

    async function nativeShareHdImage() {{
      const cleanName = document.getElementById('hd-download-link').download || 'mama-stream-hd.png';
      if (!_hdBlob && _hdCanvas) {{
        _hdBlob = await new Promise(resolve => _hdCanvas.toBlob(resolve, 'image/png'));
      }}
      if (_hdBlob && navigator.canShare) {{
        const file = new File([_hdBlob], cleanName, {{ type: 'image/png' }});
        if (navigator.canShare({{ files: [file] }})) {{
          try {{
            await navigator.share({{
              title: document.title,
              text: (document.querySelector('h1')?.textContent || 'mama.stream') + ' — Live on mama.stream',
              url: window.location.href,
              files: [file]
            }});
            return;
          }} catch (e) {{
            if (e && e.name === 'AbortError') return;
          }}
        }}
      }}
      if (navigator.share) {{
        try {{
          await navigator.share({{
            title: document.title,
            text: (document.querySelector('h1')?.textContent || 'mama.stream') + ' — Live on mama.stream',
            url: window.location.href
          }});
        }} catch (e) {{}}
      }}
      document.getElementById('hd-download-link').click();
    }}

    async function copyHdPageLink() {{
      try {{
        await navigator.clipboard.writeText(window.location.href);
        const btn = document.getElementById('hd-copy-btn');
        btn.textContent = '✅ Copied!';
        setTimeout(() => {{ btn.textContent = '🔗 Copy Link'; }}, 2000);
      }} catch (e) {{}}
    }}
  </script>
</body>
</html>"""


@router.get("/robots.txt", response_class=PlainTextResponse, include_in_schema=False)
def robots_txt():
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Sitemap: https://mama.stream/sitemap.xml\n"
    )


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap_index():
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        '  <sitemap><loc>https://mama.stream/sitemap-core.xml</loc></sitemap>\n'
        '  <sitemap><loc>https://mama.stream/sitemap-artists.xml</loc></sitemap>\n'
        '  <sitemap><loc>https://mama.stream/sitemap-albums.xml</loc></sitemap>\n'
        '  <sitemap><loc>https://mama.stream/sitemap-songs.xml</loc></sitemap>\n'
        '</sitemapindex>'
    )
    return Response(content=xml, media_type="application/xml")


@router.get("/sitemap-core.xml", include_in_schema=False)
def sitemap_core():
    static_paths = [
        "/",
        "/spotify-royalty-calculator",
        "/most-streamed-songs-on-spotify",
        "/spotify-top-artists",
        "/spotify-artist-stats",
        "/spotify-monthly-listeners",
        "/most-streamed-albums-on-spotify",
        "/spotify-stream-counter",
        "/spotify-billions-club",
        "/spotify-wrapped-2026",
        "/how-to-see-spotify-wrapped",
        "/apple-music-wrapped-2026",
        "/kworb-alternative",
        "/spotify-global-top-100",
        "/billboard-hot-100-spotify",
        "/youtube-music-charts",
        "/spotify-vs-youtube-payouts",
        "/how-many-streams-to-go-platinum",
        "/most-streamed-female-artists-on-spotify",
        "/most-streamed-kpop-artists-on-spotify",
        "/spotify-viral-songs-today",
    ]
    urls = [
        f"<url><loc>https://mama.stream{p}</loc><changefreq>daily</changefreq><priority>{'1.0' if p == '/' else '0.9'}</priority></url>"
        for p in static_paths
    ]
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>"
    )
    return Response(content=xml, media_type="application/xml")


@router.get("/sitemap-artists.xml", include_in_schema=False)
def sitemap_artists():
    urls = []
    try:
        conn = _storage._get_connection()
        rows = conn.execute(
            "SELECT name FROM artists WHERE total_streams > 0 ORDER BY total_streams DESC"
        ).fetchall()
        conn.close()
        for (name,) in rows:
            slug = _slugify(name)
            urls.append(
                f"<url><loc>https://mama.stream/artist/{slug}-spotify-streams</loc><changefreq>daily</changefreq><priority>0.8</priority></url>"
            )
            urls.append(
                f"<url><loc>https://mama.stream/catalog/{slug}-discography</loc><changefreq>daily</changefreq><priority>0.7</priority></url>"
            )
    except Exception:
        pass
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>"
    )
    return Response(content=xml, media_type="application/xml")


@router.get("/sitemap-albums.xml", include_in_schema=False)
def sitemap_albums():
    urls = []
    try:
        conn = _storage._get_connection()
        rows = conn.execute(
            """
            SELECT artist_name, title
            FROM (
                SELECT artist_name, title, total_streams,
                       ROW_NUMBER() OVER (PARTITION BY LOWER(artist_name), LOWER(title) ORDER BY total_streams DESC) as rn
                FROM albums
                WHERE total_streams >= 10000000
            ) WHERE rn = 1
            ORDER BY total_streams DESC LIMIT 5000
            """
        ).fetchall()
        conn.close()
        for artist, title in rows:
            urls.append(
                f"<url><loc>https://mama.stream/album/{_slugify(artist)}/{_slugify(title)}-streams</loc>"
                f"<changefreq>weekly</changefreq><priority>0.7</priority></url>"
            )
    except Exception:
        pass
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>"
    )
    return Response(content=xml, media_type="application/xml")


@router.get("/sitemap-songs.xml", include_in_schema=False)
def sitemap_songs():
    urls = []
    try:
        conn = _storage._get_connection()
        rows = conn.execute(
            """
            SELECT artist_name, title
            FROM (
                SELECT artist_name, title, total_streams,
                       ROW_NUMBER() OVER (PARTITION BY LOWER(artist_name), LOWER(title) ORDER BY total_streams DESC) as rn
                FROM tracks
                WHERE total_streams >= 10000000
            ) WHERE rn = 1
            ORDER BY total_streams DESC LIMIT 15000
            """
        ).fetchall()
        conn.close()
        for artist, title in rows:
            urls.append(
                f"<url><loc>https://mama.stream/song/{_slugify(artist)}/{_slugify(title)}-streams</loc>"
                f"<changefreq>weekly</changefreq><priority>0.6</priority></url>"
            )
    except Exception:
        pass
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>"
    )
    return Response(content=xml, media_type="application/xml")


# 1. /spotify-royalty-calculator
@router.get("/spotify-royalty-calculator", response_class=HTMLResponse, include_in_schema=False)
def seo_royalty_calculator():
    tiers = [100_000, 1_000_000, 10_000_000, 100_000_000, 1_000_000_000]
    rows_html = "".join(
        f"<tr><td><strong>{_fmt_num(t)}</strong> ({_fmt_compact(t)})</td>"
        f"<td class='num'>${t * 0.0033:,.0f}</td>"
        f"<td class='num' style='color:var(--green); font-weight:800;'>${t * 0.0038:,.0f}</td>"
        f"<td class='num'>${t * 0.0045:,.0f}</td></tr>"
        for t in tiers
    )
    body = f"""
    <div class="card">
      <h2 style="margin-top:0;">Spotify Stream Payout Calculator</h2>
      <div class="calc-box">
        <input type="number" id="calc-streams" value="1000000" min="0" step="10000" aria-label="Number of Spotify streams">
        <button class="cta-btn" style="border:none; cursor:pointer;" onclick="calcPayout()">Calculate Payout</button>
      </div>
      <div class="stat-grid">
        <div class="stat-box"><div class="stat-label">Estimated Average ($0.0038/stream)</div><div class="stat-val" id="res-avg">$3,800</div></div>
        <div class="stat-box"><div class="stat-label">Conservative ($0.0033/stream)</div><div class="stat-val" id="res-low" style="color:var(--blue);">$3,300</div></div>
        <div class="stat-box"><div class="stat-label">Top Tier ($0.0045/stream)</div><div class="stat-val" id="res-high">$4,500</div></div>
      </div>
      <script>
        function calcPayout() {{
          var s = parseFloat(document.getElementById('calc-streams').value || 0);
          document.getElementById('res-avg').textContent = '$' + Math.round(s * 0.0038).toLocaleString();
          document.getElementById('res-low').textContent = '$' + Math.round(s * 0.0033).toLocaleString();
          document.getElementById('res-high').textContent = '$' + Math.round(s * 0.0045).toLocaleString();
        }}
        document.getElementById('calc-streams').addEventListener('input', calcPayout);
      </script>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">How Much Does Spotify Pay Per Stream? (Payout Table)</h2>
      <table>
        <thead><tr><th>Spotify Streams</th><th class="num">Low Est. ($0.0033)</th><th class="num">Avg Est. ($0.0038)</th><th class="num">High Est. ($0.0045)</th></tr></thead>
        <tbody>{rows_html}</tbody>
      </table>
    </div>"""
    schema = (
        '{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question",'
        '"name":"How much does Spotify pay per stream?","acceptedAnswer":{"@type":"Answer",'
        '"text":"Spotify pays approximately $0.0033 to $0.0045 per stream on average, or around $3,800 per 1,000,000 streams."}}]}'
    )
    return _render_shell(
        title="Spotify Royalty Calculator — How Much Does Spotify Pay Per Stream? | mama.stream",
        description="Calculate exact Spotify streaming payouts for 100K, 1M, 100M, and 1 Billion streams with real-time royalty rates.",
        canonical_path="/spotify-royalty-calculator",
        h1="Spotify Royalty Calculator",
        subtitle="Estimate how much Spotify pays per stream across 1,000 to 1,000,000,000+ streams.",
        body_html=body,
        schema_json=schema,
        app_cta_hash="#calculator",
    )


# 2. /most-streamed-songs-on-spotify & 8. /spotify-billions-club
def _songs_table_page(title: str, description: str, path: str, h1: str, sub: str, min_streams: int, app_hash: str) -> str:
    conn = _storage._get_connection()
    rows = conn.execute(
        """
        SELECT title, artist_name, total_streams, daily_streams
        FROM (
            SELECT title, artist_name, total_streams, daily_streams,
                   ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY total_streams DESC) as rn
            FROM tracks
            WHERE total_streams >= ?
        ) WHERE rn = 1
        ORDER BY total_streams DESC LIMIT 100
        """,
        (min_streams,),
    ).fetchall()
    conn.close()
    tr_html = "".join(
        f"<tr><td>{i}</td><td><strong>{html_lib.escape(r[0])}</strong></td>"
        f"<td><a href='/artist/{_slugify(r[1])}-spotify-streams'>{html_lib.escape(r[1])}</a></td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(r[2])}</td>"
        f"<td class='num'>+{_fmt_num(r[3])}</td></tr>"
        for i, r in enumerate(rows, 1)
    )
    body = f"""
    <div class="card">
      <table>
        <thead><tr><th>#</th><th>Song Title</th><th>Artist</th><th class="num">Total Streams</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{tr_html}</tbody>
      </table>
    </div>"""
    return _render_shell(
        title=title, description=description, canonical_path=path,
        h1=h1, subtitle=sub, body_html=body, app_cta_hash=app_hash,
    )


@router.get("/most-streamed-songs-on-spotify", response_class=HTMLResponse, include_in_schema=False)
def seo_most_streamed_songs():
    return _songs_table_page(
        title="Top 100 Most Streamed Songs on Spotify of All Time (2026 Live) | mama.stream",
        description="Updated daily: see the #1 most streamed song on Spotify of all time, full Top 100 rankings, Billions Club totals, and daily stream gains.",
        path="/most-streamed-songs-on-spotify",
        h1="Most Streamed Songs on Spotify",
        sub="Live updated ranking of the highest-streamed tracks in Spotify history.",
        min_streams=500_000_000,
        app_hash="#billions",
    )


@router.get("/spotify-billions-club", response_class=HTMLResponse, include_in_schema=False)
def seo_billions_club():
    return _songs_table_page(
        title="Spotify Billions Club — Every Song With 1 Billion+ Streams | mama.stream",
        description="Complete live list of songs in the Spotify Billions Club (1,000,000,000+ streams) updated daily.",
        path="/spotify-billions-club",
        h1="Spotify Billions Club (1B+ Streams)",
        sub="Every certified track that has crossed 1,000,000,000 streams on Spotify.",
        min_streams=1_000_000_000,
        app_hash="#billions",
    )


# 3. /spotify-top-artists & 4. /spotify-artist-stats
def _artists_table_page(title: str, description: str, path: str, h1: str, sub: str, order_col: str, app_hash: str) -> str:
    conn = _storage._get_connection()
    rows = conn.execute(
        f"""
        SELECT name, country, flag, total_streams, monthly_listeners, daily_streams, tracks_over_1b
        FROM artists
        WHERE {order_col} > 0
        ORDER BY {order_col} DESC LIMIT 100
        """
    ).fetchall()
    conn.close()
    tr_html = "".join(
        f"<tr><td>{i}</td>"
        f"<td>{html_lib.escape(r[2] or '🎵')} <a href='/artist/{_slugify(r[0])}-spotify-streams'><strong>{html_lib.escape(r[0])}</strong></a></td>"
        f"<td>{html_lib.escape(r[1] or 'Global')}</td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(r[3])}</td>"
        f"<td class='num'>{_fmt_num(r[4]) if r[4] else '-'}</td>"
        f"<td class='num'>+{_fmt_num(r[5])}</td></tr>"
        for i, r in enumerate(rows, 1)
    )
    body = f"""
    <div class="card">
      <table>
        <thead><tr><th>#</th><th>Artist</th><th>Country</th><th class="num">Total Streams</th><th class="num">Monthly Listeners</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{tr_html}</tbody>
      </table>
    </div>"""
    return _render_shell(
        title=title, description=description, canonical_path=path,
        h1=h1, subtitle=sub, body_html=body, app_cta_hash=app_hash,
    )


@router.get("/spotify-top-artists", response_class=HTMLResponse, include_in_schema=False)
def seo_top_artists():
    return _artists_table_page(
        title="Spotify Top Artists — Most Streamed Artists of All Time | mama.stream",
        description="Live ranking of the top 100 most streamed artists on Spotify including Drake, Taylor Swift, Bad Bunny, and The Weeknd.",
        path="/spotify-top-artists",
        h1="Spotify Top Artists (All-Time Streams)",
        sub="Top 100 most streamed artists on Spotify updated daily.",
        order_col="total_streams",
        app_hash="#artists",
    )


@router.get("/spotify-artist-stats", response_class=HTMLResponse, include_in_schema=False)
def seo_artist_stats():
    return _artists_table_page(
        title="Spotify Artist Stats — Live Streams, Listeners & Daily Velocity | mama.stream",
        description="Check live Spotify artist stats, total catalog streams, daily gains, and monthly listeners for 3,000+ artists.",
        path="/spotify-artist-stats",
        h1="Spotify Artist Stats & Catalog Analytics",
        sub="Click any artist below to inspect full discography streams, daily gains, and monthly listeners.",
        order_col="daily_streams",
        app_hash="#artists",
    )


# 5. /spotify-monthly-listeners
@router.get("/spotify-monthly-listeners", response_class=HTMLResponse, include_in_schema=False)
def seo_monthly_listeners():
    return _artists_table_page(
        title="Spotify Monthly Listeners Leaderboard (Live Top 100) | mama.stream",
        description="See which artists have the highest monthly listeners on Spotify today, updated automatically.",
        path="/spotify-monthly-listeners",
        h1="Spotify Monthly Listeners Leaderboard",
        sub="Artists with the largest active monthly audiences on Spotify.",
        order_col="monthly_listeners",
        app_hash="#listeners",
    )


# 6. /most-streamed-albums-on-spotify
@router.get("/most-streamed-albums-on-spotify", response_class=HTMLResponse, include_in_schema=False)
def seo_top_albums():
    from api.app import _fetch_accurate_top_studio_albums
    conn = _storage._get_connection()
    c = conn.cursor()
    albums = _fetch_accurate_top_studio_albums(c, limit=40)
    conn.close()
    tr_html = "".join(
        f"<tr><td>{i}</td><td><strong>{html_lib.escape(a['title'])}</strong></td>"
        f"<td><a href='/artist/{_slugify(a['artist_name'])}-spotify-streams'>{html_lib.escape(a['artist_name'])}</a></td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(a['total_streams'])}</td>"
        f"<td class='num'>+{_fmt_num(a.get('daily_streams', 0))}</td></tr>"
        for i, a in enumerate(albums, 1)
    )
    body = f"""
    <div class="card">
      <table>
        <thead><tr><th>#</th><th>Studio Album</th><th>Artist</th><th class="num">Total Streams</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{tr_html}</tbody>
      </table>
    </div>"""
    return _render_shell(
        title="Top 100 Most Streamed Albums on Spotify of All Time (2026 Live) | mama.stream",
        description="Updated daily: live ranking of the most streamed studio albums in Spotify history including Un Verano Sin Ti, Starboy, SOUR, and Divide.",
        canonical_path="/most-streamed-albums-on-spotify",
        h1="Most Streamed Albums on Spotify",
        subtitle="Accurate global ranking of top Spotify studio albums updated daily.",
        body_html=body,
        app_cta_hash="#grid",
    )


# 7. /spotify-stream-counter
@router.get("/spotify-stream-counter", response_class=HTMLResponse, include_in_schema=False)
def seo_stream_counter(q: Optional[str] = Query(None)):
    conn = _storage._get_connection()
    if q and q.strip():
        like = f"%{q.strip()}%"
        rows = conn.execute(
            "SELECT title, artist_name, total_streams, daily_streams FROM tracks WHERE title LIKE ? OR artist_name LIKE ? ORDER BY total_streams DESC LIMIT 50",
            (like, like),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT title, artist_name, total_streams, daily_streams FROM tracks ORDER BY total_streams DESC LIMIT 30"
        ).fetchall()
    conn.close()
    tr_html = "".join(
        f"<tr><td><strong>{html_lib.escape(r[0])}</strong></td>"
        f"<td><a href='/artist/{_slugify(r[1])}-spotify-streams'>{html_lib.escape(r[1])}</a></td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(r[2])}</td>"
        f"<td class='num'>+{_fmt_num(r[3])}</td></tr>"
        for r in rows
    )
    body = f"""
    <div class="card">
      <form method="get" action="/spotify-stream-counter" class="calc-box">
        <input type="text" name="q" value="{html_lib.escape(q or '')}" placeholder="Search any song or artist name..." aria-label="Search song or artist">
        <button type="submit" class="cta-btn" style="border:none; cursor:pointer;">Check Stream Count</button>
      </form>
      <table>
        <thead><tr><th>Song</th><th>Artist</th><th class="num">Total Streams</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{tr_html}</tbody>
      </table>
    </div>"""
    return _render_shell(
        title="Spotify Stream Counter — Check Live Song & Artist Streams | mama.stream",
        description="Free live Spotify stream counter. Search any song or artist to see exact total Spotify streams and daily stream velocity.",
        canonical_path="/spotify-stream-counter",
        h1="Live Spotify Stream Counter",
        subtitle="Search 510,000+ indexed tracks and 3,000+ artists for exact Spotify stream counts.",
        body_html=body,
        app_cta_hash="#grid",
    )


# 9 & 10. Programmatic /artist/{slug} SEO pages (e.g. /artist/taylor-swift-spotify-streams)
@router.get("/artist/{slug}", response_class=HTMLResponse, include_in_schema=False)
def seo_artist_profile(slug: str):
    conn = _storage._get_connection()
    matched = _find_artist_by_slug(conn, slug)

    if not matched:
        conn.close()
        raise HTTPException(status_code=404, detail="Artist not found")

    aid, name, country, flag, genre, img_url, total_s, daily_s, listeners, t_count, o100m, o1b = matched
    global_rank = conn.execute(
        "SELECT COUNT(*) + 1 FROM artists WHERE total_streams > ?", (total_s or 0,)
    ).fetchone()[0]
    tracks = conn.execute(
        """
        SELECT title, total_streams, daily_streams
        FROM tracks
        WHERE artist_id = ? OR LOWER(artist_name) = LOWER(?)
        ORDER BY total_streams DESC LIMIT 40
        """,
        (aid, name),
    ).fetchall()
    conn.close()
    if not tracks:
        fb_tracks, _ = _fallback_live_catalog(name, need_tracks=True, need_albums=False)
        if fb_tracks:
            tracks = fb_tracks[:40]

    total_s = total_s or 0
    daily_s = daily_s or 0
    est_royalty = int(total_s * 0.0038)
    yearly_proj = daily_s * 365
    top_song_name = tracks[0][0] if tracks else "their top track"
    top_song_streams = tracks[0][1] if tracks else 0

    a_slug = _slugify(name)
    tr_html = "".join(
        f"<tr><td>{i}</td><td><a href='/song/{a_slug}/{_slugify(t[0])}-streams'><strong>{html_lib.escape(t[0])}</strong></a></td>"
        f"<td><span style='font-size:0.78rem;'>{_riaa_badge(t[1])}</span></td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(t[1])}</td>"
        f"<td class='num'>+{_fmt_num(t[2])}</td></tr>"
        for i, t in enumerate(tracks, 1)
    )
    engagement_hub = _build_artist_engagement_hub(name, total_s, daily_s, tracks, [])
    img_block = (
        f'<img src="{html_lib.escape(img_url)}" alt="{html_lib.escape(name)}" style="width:96px; height:96px; border-radius:50%; object-fit:cover; margin-bottom:14px; border:2px solid var(--green);">'
        if img_url
        else ""
    )
    body = f"""
    <div class="card" style="display:flex; flex-direction:column; gap:14px;">
      <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:12px;">
        <div>{img_block}</div>
        <a class="nav-pill" href="/catalog/{a_slug}-discography">View Full {html_lib.escape(name)} Discography &amp; Albums →</a>
      </div>
      <div class="stat-grid">
        <div class="stat-box"><div class="stat-label">Total Spotify Streams</div><div class="stat-val">{_fmt_compact(total_s)}</div></div>
        <div class="stat-box"><div class="stat-label">Monthly Listeners</div><div class="stat-val" style="color:var(--blue);">{_fmt_num(listeners) if listeners else '-'}</div></div>
        <div class="stat-box"><div class="stat-label">Daily Streams</div><div class="stat-val">+{_fmt_num(daily_s)}</div></div>
        <div class="stat-box"><div class="stat-label">Global Rank / 100M+ Hits</div><div class="stat-val" style="color:#fff;">#{global_rank:,} • {o100m or 0} hits</div></div>
      </div>
    </div>
    {engagement_hub}
    <div class="card">
      <h2 style="margin-top:0;">{html_lib.escape(name)} Streaming Intelligence &amp; Earnings</h2>
      <p><strong>{html_lib.escape(name)}</strong> ranks <strong>#{global_rank:,} globally</strong> on mama.stream with <strong>{_fmt_num(total_s)} total Spotify streams</strong> across {t_count or len(tracks)} tracked songs. Based on Spotify&rsquo;s average global payout rate (~$0.0038/stream), {html_lib.escape(name)}&rsquo;s catalog has generated an estimated <strong>${est_royalty:,.0f} USD</strong> in gross Spotify streaming royalties.</p>
      <p>At the current pace of <strong>+{_fmt_num(daily_s)} daily streams</strong>, {html_lib.escape(name)} is projected to add approximately <strong>{_fmt_compact(yearly_proj)}</strong> new streams over the next 12 months. Their #1 most streamed track on Spotify is <strong>{html_lib.escape(top_song_name)}</strong> with <strong>{_fmt_num(top_song_streams)}</strong> plays, alongside <strong>{o100m or 0}</strong> songs over 100M streams and <strong>{o1b or 0}</strong> songs in the Billions Club.</p>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">Top Streamed Songs by {html_lib.escape(name)}</h2>
      <table>
        <thead><tr><th>#</th><th>Song Title</th><th>RIAA Tier</th><th class="num">Total Streams</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{tr_html or '<tr><td colspan="5">Discography syncing daily.</td></tr>'}</tbody>
      </table>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">Frequently Asked Questions About {html_lib.escape(name)}</h2>
      <p><strong>How many Spotify streams does {html_lib.escape(name)} have?</strong><br>{html_lib.escape(name)} has {_fmt_num(total_s)} total Spotify streams and gains approximately {_fmt_num(daily_s)} streams per day.</p>
      <p><strong>How much money has {html_lib.escape(name)} made from Spotify?</strong><br>At standard royalty rates ($0.0038/stream average), {_fmt_num(total_s)} streams equates to roughly ${est_royalty:,.0f} USD in gross Spotify payouts.</p>
      <p><strong>What is {html_lib.escape(name)}&rsquo;s most streamed song on Spotify?</strong><br>{html_lib.escape(top_song_name)} is {html_lib.escape(name)}&rsquo;s biggest Spotify hit with {_fmt_num(top_song_streams)} streams.</p>
    </div>"""
    import json as _json
    schema = _json.dumps([
        {
            "@context": "https://schema.org",
            "@type": "MusicGroup",
            "name": name,
            "url": f"https://mama.stream/artist/{a_slug}-spotify-streams",
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": f"How many Spotify streams does {name} have?",
                    "acceptedAnswer": {"@type": "Answer", "text": f"{name} has {_fmt_num(total_s)} total Spotify streams and adds {_fmt_num(daily_s)} streams daily."},
                },
                {
                    "@type": "Question",
                    "name": f"How much money has {name} made from Spotify?",
                    "acceptedAnswer": {"@type": "Answer", "text": f"At $0.0038 per stream average, {_fmt_num(total_s)} streams generates roughly ${est_royalty:,.0f} USD in gross Spotify payouts."},
                },
                {
                    "@type": "Question",
                    "name": f"What is {name}'s most streamed song on Spotify?",
                    "acceptedAnswer": {"@type": "Answer", "text": f"{top_song_name} is {name}'s most streamed song on Spotify with {_fmt_num(top_song_streams)} streams."},
                },
                {
                    "@type": "Question",
                    "name": f"How many songs does {name} have on Spotify?",
                    "acceptedAnswer": {"@type": "Answer", "text": f"{name} has {_fmt_num(t_count or len(tracks))} indexed songs on Spotify, including {o100m or 0} tracks over 100M streams and {o1b or 0} Billions Club hits."},
                },
            ],
        },
    ])
    return _render_shell(
        title=f"{name} Spotify Streams, Monthly Listeners & {t_count or len(tracks)} Songs | mama.stream",
        description=f"{name} has {_fmt_num(t_count or len(tracks))} indexed songs and {_fmt_num(total_s)} total Spotify streams ({_fmt_num(listeners)} monthly listeners). Live daily gains and top tracks.",
        canonical_path=f"/artist/{a_slug}-spotify-streams",
        h1=f"{name} Spotify Streams & Stats",
        subtitle=f"{flag or '🎵'} {country or 'Global'} • {genre or 'Music'} • Updated daily on mama.stream",
        body_html=body,
        schema_json=schema,
        app_cta_hash=f"#artist/{urllib.parse.quote(name)}",
    )


_MULTI_PLATFORM_CACHE: Dict[str, Any] = {}


def _riaa_badge(streams: int) -> str:
    s = int(streams or 0)
    units = s // 150
    if units >= 10_000_000:
        return "💎 Diamond"
    if units >= 1_000_000:
        return f"💿 {units // 1_000_000}x Plat"
    if units >= 500_000:
        return "🥇 Gold"
    return "🎵 Active"


def _fetch_multi_platform_stats(name: str, total_s: int, daily_s: int) -> Dict[str, Any]:
    """Fetch & cache YouTube, Audiomack/Apple/Boomplay, and Deezer fan stats for SEO pages."""
    key = (name or "").lower().strip()
    now = time.time()
    cached = _MULTI_PLATFORM_CACHE.get(key)
    if cached and (now - cached["ts"]) < 1800:
        return cached["data"]

    yt_views, yt_subs, yt_videos = 0, 0, 0
    dz_fans = 0
    apple_est = int((total_s or 0) * 0.42)
    am_est = int((total_s or 0) * 0.08)

    try:
        from api.app import youtube, audiomack
        yt = youtube.get_artist_channel_stats(name) or {}
        yt_views = int(yt.get("view_count") or 0)
        yt_subs = int(yt.get("subscriber_count") or 0)
        yt_videos = int(yt.get("video_count") or 0)
        plat = audiomack.get_artist_platform_stats(
            artist_name=name, spotify_streams=total_s or 0, yt_views=yt_views
        ) or {}
        if isinstance(plat, dict):
            ap = plat.get("apple_music") or {}
            am = plat.get("audiomack") or {}
            if ap.get("estimated_streams"):
                apple_est = int(ap["estimated_streams"])
            if am.get("plays"):
                am_est = int(am["plays"])
    except Exception:
        pass

    try:
        import json as _json
        import urllib.request as _ureq
        dz_u = f"https://api.deezer.com/search/artist?q={urllib.parse.quote(name)}&limit=1"
        req = _ureq.Request(dz_u, headers={"User-Agent": "Mozilla/5.0"})
        with _ureq.urlopen(req, timeout=3) as r:
            dz_res = (_json.loads(r.read().decode("utf-8", "ignore")).get("data") or [])
            if dz_res:
                dz_fans = int(dz_res[0].get("nb_fan") or 0)
    except Exception:
        pass

    data = {
        "yt_views": yt_views,
        "yt_subs": yt_subs,
        "yt_videos": yt_videos,
        "dz_fans": dz_fans,
        "apple_est": apple_est,
        "am_est": am_est,
    }
    _MULTI_PLATFORM_CACHE[key] = {"ts": now, "data": data}
    return data


def _build_artist_engagement_hub(name: str, total_s: int, daily_s: int, tracks: list, albums: list) -> str:
    """Render a clean multi-platform + RIAA + milestone engagement section."""
    total_s = int(total_s or 0)
    daily_s = int(daily_s or 0)
    mp = _fetch_multi_platform_stats(name, total_s, daily_s)
    riaa_units = total_s // 150
    yr_proj = daily_s * 365

    # Next milestone progress bar
    milestones = [100_000_000, 500_000_000, 1_000_000_000, 5_000_000_000, 10_000_000_000, 25_000_000_000, 50_000_000_000, 100_000_000_000, 150_000_000_000, 200_000_000_000]
    next_m = next((m for m in milestones if m > total_s), (total_s // 50_000_000_000 + 1) * 50_000_000_000)
    pct = min(99, int((total_s / next_m) * 100)) if next_m > 0 else 100
    days_to_m = f"~{max(1, (next_m - total_s) // daily_s):,} days" if daily_s > 0 else "Tracking"

    yt_val = _fmt_compact(mp["yt_views"]) if mp["yt_views"] > 0 else "Live Sync"
    yt_sub_txt = f"{_fmt_compact(mp['yt_subs'])} subs" if mp["yt_subs"] > 0 else "Official Channel"
    dz_txt = f"{_fmt_compact(mp['dz_fans'])} Deezer fans" if mp["dz_fans"] > 0 else "Global Catalog"
    a_enc = urllib.parse.quote(name)

    return f"""
    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:14px;">
        <h2 style="margin:0;">Multi-Platform Streaming &amp; Career Milestones</h2>
        <span style="font-size:0.78rem; color:var(--muted);">{html_lib.escape(dz_txt)} • {len(albums)} albums • {len(tracks)} top tracks</span>
      </div>
      <div class="stat-grid" style="margin-bottom:14px;">
        <div class="stat-box" style="border-left:3px solid var(--green);">
          <div class="stat-label">Spotify Catalog</div>
          <div class="stat-val">{_fmt_compact(total_s)}</div>
          <div style="font-size:0.74rem; color:var(--muted); margin-top:4px;">+{_fmt_compact(daily_s)} / day</div>
        </div>
        <div class="stat-box" style="border-left:3px solid #ef4444;">
          <div class="stat-label">YouTube Views</div>
          <div class="stat-val" style="color:#f87171;">{yt_val}</div>
          <div style="font-size:0.74rem; color:var(--muted); margin-top:4px;">{yt_sub_txt}</div>
        </div>
        <div class="stat-box" style="border-left:3px solid #ec4899;">
          <div class="stat-label">Apple Music (Est.)</div>
          <div class="stat-val" style="color:#f472b6;">{_fmt_compact(mp['apple_est'])}</div>
          <div style="font-size:0.74rem; color:var(--muted); margin-top:4px;">Global Replay tier</div>
        </div>
        <div class="stat-box" style="border-left:3px solid #f59e0b;">
          <div class="stat-label">RIAA Equiv. Units</div>
          <div class="stat-val" style="color:#fbbf24;">{_fmt_compact(riaa_units)}</div>
          <div style="font-size:0.74rem; color:var(--muted); margin-top:4px;">+{_fmt_compact(yr_proj)} streams / yr</div>
        </div>
      </div>
      <div style="background:rgba(255,255,255,0.03); border:1px solid var(--border); border-radius:10px; padding:12px 14px; margin-bottom:12px;">
        <div style="display:flex; justify-content:space-between; font-size:0.82rem; margin-bottom:6px;">
          <span>Next Milestone: <strong>{_fmt_compact(next_m)} Spotify Streams</strong></span>
          <span style="color:var(--green); font-weight:700;">{pct}% ({days_to_m})</span>
        </div>
        <div style="height:8px; background:rgba(255,255,255,0.08); border-radius:999px; overflow:hidden;">
          <div style="width:{pct}%; height:100%; background:linear-gradient(90deg, var(--green), var(--blue)); border-radius:999px;"></div>
        </div>
      </div>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <a class="nav-pill" href="/#artist/{a_enc}">⚔️ Compare {html_lib.escape(name)} in Live App</a>
        <a class="nav-pill" href="/spotify-royalty-calculator">💰 Royalty Calculator</a>
        <a class="nav-pill" href="/how-many-streams-to-go-platinum">💿 RIAA Platinum Guide</a>
      </div>
    </div>"""


def _fallback_live_catalog(name: str, need_tracks: bool = True, need_albums: bool = True):
    """Fetch live tracks & albums when SQLite lacks rows for an artist (e.g. Don Toliver on cold Cloud Run DB)."""
    fb_tracks = []
    fb_albums = []
    try:
        from api.app import get_artist_discography
        disco = get_artist_discography(name)
        if isinstance(disco, dict):
            if need_tracks:
                for s in (disco.get("songs") or [])[:50]:
                    t_title = s.get("title") or ""
                    if t_title:
                        fb_tracks.append((t_title, int(s.get("total_streams") or 0), int(s.get("daily_streams") or 0)))
            if need_albums:
                for a in (disco.get("albums") or [])[:30]:
                    a_title = a.get("title") or ""
                    if a_title:
                        fb_albums.append((a_title, int(a.get("total_streams") or 0), int(a.get("daily_streams") or 0), a.get("release_year") or ""))
    except Exception:
        pass
    if need_tracks and not fb_tracks and name:
        try:
            import json as _json
            import urllib.request as _ureq
            dz_t_url = f"https://api.deezer.com/search/track?q={urllib.parse.quote(name)}&limit=30"
            dz_t_req = _ureq.Request(dz_t_url, headers={"User-Agent": "Mozilla/5.0"})
            with _ureq.urlopen(dz_t_req, timeout=5) as resp:
                dz_t_data = _json.loads(resp.read().decode("utf-8", "ignore"))
            seen_trk = set()
            n_low = name.lower().strip()
            for item in dz_t_data.get("data") or []:
                t_title = (item.get("title") or "").strip()
                dz_art = ((item.get("artist") or {}).get("name") or "").lower().strip()
                if t_title and t_title.lower() not in seen_trk and (not dz_art or n_low in dz_art or dz_art in n_low):
                    seen_trk.add(t_title.lower())
                    fb_tracks.append((t_title, 0, 0))
        except Exception:
            pass
    if need_albums and not fb_albums and name:
        seen_alb = set()
        n_low = name.lower().strip()
        try:
            import json as _json
            import urllib.request as _ureq
            dz_url = f"https://api.deezer.com/search/album?q={urllib.parse.quote(name)}&limit=15"
            dz_req = _ureq.Request(dz_url, headers={"User-Agent": "Mozilla/5.0"})
            with _ureq.urlopen(dz_req, timeout=8) as resp:
                dz_data = _json.loads(resp.read().decode("utf-8", "ignore"))
            items = dz_data.get("data") or []
            for item in items:
                a_title = (item.get("title") or "").strip()
                dz_art = ((item.get("artist") or {}).get("name") or "").lower().strip()
                if a_title and a_title.lower() not in seen_alb and (not dz_art or n_low in dz_art or dz_art in n_low):
                    seen_alb.add(a_title.lower())
                    fb_albums.append((a_title, 0, 0, ""))
            if not fb_albums and items:
                for item in items[:10]:
                    a_title = (item.get("title") or "").strip()
                    if a_title and a_title.lower() not in seen_alb:
                        seen_alb.add(a_title.lower())
                        fb_albums.append((a_title, 0, 0, ""))
        except Exception:
            pass
        if not fb_albums:
            try:
                import json as _json
                import urllib.request as _ureq
                it_url = f"https://itunes.apple.com/search?term={urllib.parse.quote(name)}&entity=album&limit=15"
                it_req = _ureq.Request(it_url, headers={"User-Agent": "Mozilla/5.0"})
                with _ureq.urlopen(it_req, timeout=6) as resp:
                    it_data = _json.loads(resp.read().decode("utf-8", "ignore"))
                for item in it_data.get("results") or []:
                    a_title = (item.get("collectionName") or "").strip()
                    it_art = (item.get("artistName") or "").lower().strip()
                    yr = (item.get("releaseDate") or "")[:4]
                    if a_title and a_title.lower() not in seen_alb and (not it_art or n_low in it_art or it_art in n_low):
                        seen_alb.add(a_title.lower())
                        fb_albums.append((a_title, 0, 0, yr))
            except Exception:
                pass
    return fb_tracks, fb_albums


_ARTIST_SLUG_CACHE: Dict[str, Any] = {"ts": 0.0, "map": {}}


def _find_artist_by_slug(conn, slug: str):
    clean = re.sub(r"-(?:spotify-streams|discography)$", "", slug.lower()).strip("-")
    # 1. O(1) cached slug lookup in artists table (refreshed every 10 min)
    now = time.time()
    if not _ARTIST_SLUG_CACHE["map"] or (now - _ARTIST_SLUG_CACHE["ts"]) > 600:
        rows = conn.execute(
            "SELECT id, name, country, flag, genre, image_url, total_streams, daily_streams, monthly_listeners, tracks_count, tracks_over_100m, tracks_over_1b FROM artists"
        ).fetchall()
        slug_map = {}
        for row in rows:
            s_key = _slugify(row[1])
            if s_key and s_key not in slug_map:
                slug_map[s_key] = row
            if row[0]:
                slug_map[row[0].lower()] = row
        _ARTIST_SLUG_CACHE["map"] = slug_map
        _ARTIST_SLUG_CACHE["ts"] = now
    if clean in _ARTIST_SLUG_CACHE["map"]:
        return _ARTIST_SLUG_CACHE["map"][clean]

    # 2. Fallback: synthesize artist record from tracks table
    t_artists = conn.execute(
        "SELECT DISTINCT artist_id, artist_name FROM tracks WHERE artist_name IS NOT NULL AND artist_name != ''"
    ).fetchall()
    for t_aid, t_name in t_artists:
        if _slugify(t_name) == clean or (t_aid and t_aid.lower() == clean):
            agg = conn.execute(
                """
                SELECT COALESCE(SUM(total_streams), 0),
                       COALESCE(SUM(daily_streams), 0),
                       COUNT(*),
                       SUM(CASE WHEN total_streams >= 100000000 THEN 1 ELSE 0 END),
                       SUM(CASE WHEN total_streams >= 1000000000 THEN 1 ELSE 0 END)
                FROM tracks
                WHERE LOWER(artist_name) = LOWER(?) OR (artist_id != '' AND artist_id = ?)
                """,
                (t_name, t_aid or ""),
            ).fetchone()
            return (t_aid or "", t_name, "", "", "", "", agg[0] or 0, agg[1] or 0, 0, agg[2] or 0, agg[3] or 0, agg[4] or 0)

    # 3. Fallback: synthesize artist record from albums table
    a_artists = conn.execute(
        "SELECT DISTINCT artist_id, artist_name FROM albums WHERE artist_name IS NOT NULL AND artist_name != ''"
    ).fetchall()
    for a_aid, a_name in a_artists:
        if _slugify(a_name) == clean or (a_aid and a_aid.lower() == clean):
            agg = conn.execute(
                """
                SELECT COALESCE(SUM(total_streams), 0),
                       COALESCE(SUM(daily_streams), 0),
                       MAX(cover_url)
                FROM albums
                WHERE LOWER(artist_name) = LOWER(?) OR (artist_id != '' AND artist_id = ?)
                """,
                (a_name, a_aid or ""),
            ).fetchone()
            return (a_aid or "", a_name, "", "", "", agg[2] or "", agg[0] or 0, agg[1] or 0, 0, 0, 0, 0)

    # 4. Fallback: live app discography resolution (Kworb + Spotify search fallback, e.g. Don Toliver)
    try:
        from api.app import get_artist_discography
        guess_name = clean.replace("-", " ").strip()
        if guess_name and len(guess_name) >= 2:
            disco = get_artist_discography(guess_name)
            art_name = (disco.get("artist_name") or "").strip() if isinstance(disco, dict) else ""
            songs = disco.get("songs", []) if isinstance(disco, dict) else []
            summary = (disco.get("summary", {}) or {}) if isinstance(disco, dict) else {}
            total_s = summary.get("Streams", {}).get("total", 0) or sum(s.get("total_streams", 0) or 0 for s in songs)
            daily_s = summary.get("Streams", {}).get("daily", 0) or sum(s.get("daily_streams", 0) or 0 for s in songs)
            if art_name and (_slugify(art_name) == clean or clean in _slugify(art_name)) and (songs or total_s > 0):
                real_id = disco.get("artist_id") or art_name
                o100m = sum(1 for s in songs if (s.get("total_streams", 0) or 0) >= 100_000_000)
                o1b = sum(1 for s in songs if (s.get("total_streams", 0) or 0) >= 1_000_000_000)
                ml = disco.get("monthly_listeners", 0) or summary.get("monthly_listeners", 0) or 0
                img = disco.get("image_url") or ""
                try:
                    _storage.upsert_artist({
                        "id": real_id,
                        "name": art_name,
                        "country": "",
                        "flag": "",
                        "genre": "",
                        "image_url": img,
                        "total_streams": total_s,
                        "daily_streams": daily_s,
                        "monthly_listeners": ml,
                        "tracks_count": len(songs),
                        "tracks_over_100m": o100m,
                        "tracks_over_1b": o1b,
                    })
                    if songs:
                        _storage.upsert_tracks(songs, artist_id=real_id, artist_name=art_name)
                    if disco.get("albums"):
                        _storage.upsert_albums(disco["albums"], artist_id=real_id, artist_name=art_name)
                except Exception:
                    pass
                return (
                    real_id, art_name,
                    "", "", "",
                    img, total_s, daily_s, ml, len(songs), o100m, o1b,
                )
    except Exception as _e:
        print(f"[SEO Tier4 Error] {slug}: {_e}")
    return None


# pSEO: /catalog/{slug} (e.g. /catalog/drake-discography)
@router.get("/catalog/{slug}", response_class=HTMLResponse, include_in_schema=False)
def seo_catalog_page(slug: str):
    conn = _storage._get_connection()
    artist = _find_artist_by_slug(conn, slug)
    if not artist:
        conn.close()
        raise HTTPException(status_code=404, detail="Artist catalog not found")

    aid, name, country, flag, genre, img_url, total_s, daily_s, listeners, t_count, o100m, o1b = artist
    a_slug = _slugify(name)
    albums = conn.execute(
        """
        SELECT title, total_streams, daily_streams, release_year
        FROM (
            SELECT title, total_streams, daily_streams, release_year,
                   ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY total_streams DESC) as rn
            FROM albums
            WHERE artist_id = ? OR LOWER(artist_name) = LOWER(?)
        ) WHERE rn = 1
        ORDER BY total_streams DESC LIMIT 30
        """,
        (aid, name),
    ).fetchall()
    tracks = conn.execute(
        """
        SELECT title, total_streams, daily_streams
        FROM (
            SELECT title, total_streams, daily_streams,
                   ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY total_streams DESC) as rn
            FROM tracks
            WHERE artist_id = ? OR LOWER(artist_name) = LOWER(?)
        ) WHERE rn = 1
        ORDER BY total_streams DESC LIMIT 50
        """,
        (aid, name),
    ).fetchall()
    conn.close()
    if not tracks or not albums:
        fb_tracks, fb_albums = _fallback_live_catalog(name, need_tracks=not tracks, need_albums=not albums)
        if not tracks and fb_tracks:
            tracks = fb_tracks[:50]
        if not albums and fb_albums:
            albums = fb_albums[:30]

    est_payout = int((total_s or 0) * 0.0038)
    alb_html = "".join(
        f"<tr><td>{i}</td><td><a href='/album/{a_slug}/{_slugify(a[0])}-streams'><strong>{html_lib.escape(a[0])}</strong></a></td>"
        f"<td>{a[3] or '-'}</td>"
        f"<td><span style='font-size:0.78rem;'>{_riaa_badge(a[1])}</span></td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(a[1])}</td>"
        f"<td class='num'>+{_fmt_num(a[2])}</td></tr>"
        for i, a in enumerate(albums, 1)
    )
    trk_html = "".join(
        f"<tr><td>{i}</td><td><a href='/song/{a_slug}/{_slugify(t[0])}-streams'><strong>{html_lib.escape(t[0])}</strong></a></td>"
        f"<td><span style='font-size:0.78rem;'>{_riaa_badge(t[1])}</span></td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(t[1])}</td>"
        f"<td class='num'>+{_fmt_num(t[2])}</td></tr>"
        for i, t in enumerate(tracks, 1)
    )
    engagement_hub = _build_artist_engagement_hub(name, total_s, daily_s, tracks, albums)
    body = f"""
    <div class="stat-grid">
      <div class="stat-box"><div class="stat-label">Catalog Streams</div><div class="stat-val">{_fmt_compact(total_s)}</div></div>
      <div class="stat-box"><div class="stat-label">Est. Catalog Royalties</div><div class="stat-val" style="color:var(--blue);">${est_payout:,.0f}</div></div>
      <div class="stat-box"><div class="stat-label">Daily Velocity</div><div class="stat-val">+{_fmt_num(daily_s)}</div></div>
      <div class="stat-box"><div class="stat-label">100M+ / 1B+ Hits</div><div class="stat-val" style="color:#fff;">{o100m or 0} / {o1b or 0}</div></div>
    </div>
    <p><a class="nav-pill" href="/artist/{a_slug}-spotify-streams">← Back to {html_lib.escape(name)} Overview</a></p>
    {engagement_hub}
    <div class="card">
      <h2 style="margin-top:0;">{html_lib.escape(name)} Albums &amp; Projects</h2>
      <table>
        <thead><tr><th>#</th><th>Album</th><th>Year</th><th>RIAA Tier</th><th class="num">Total Streams</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{alb_html or '<tr><td colspan="6">No album records indexed yet — see full song catalog below.</td></tr>'}</tbody>
      </table>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">Top 50 Tracks in {html_lib.escape(name)}'s Catalog</h2>
      <table>
        <thead><tr><th>#</th><th>Song</th><th>RIAA Tier</th><th class="num">Total Streams</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{trk_html or '<tr><td colspan="5">Tracks syncing daily.</td></tr>'}</tbody>
      </table>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">{html_lib.escape(name)} Discography FAQ</h2>
      <p><strong>How many songs does {html_lib.escape(name)} have on Spotify?</strong><br>{html_lib.escape(name)} has <strong>{_fmt_num(t_count or len(tracks))}</strong> indexed songs on Spotify totaling <strong>{_fmt_num(total_s)}</strong> streams ({o100m or 0} songs over 100M streams, {o1b or 0} over 1B).</p>
      <p style="margin-bottom:0;"><strong>How many albums &amp; projects are tracked?</strong><br>This catalog tracks <strong>{len(albums)}</strong> major albums &amp; projects and {html_lib.escape(name)}'s top 50 songs by total streams.</p>
    </div>"""
    import json as _json
    song_total_cnt = t_count or len(tracks)
    schema = _json.dumps([
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"{name} Spotify Discography & Catalog Streams",
            "url": f"https://mama.stream/catalog/{a_slug}-discography",
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": f"How many songs does {name} have?",
                    "acceptedAnswer": {"@type": "Answer", "text": f"{name} has {song_total_cnt} indexed songs on Spotify totaling {_fmt_num(total_s)} streams, including {o100m or 0} songs over 100M streams and {o1b or 0} Billions Club hits."},
                },
                {
                    "@type": "Question",
                    "name": f"How many albums does {name} have on Spotify?",
                    "acceptedAnswer": {"@type": "Answer", "text": f"{name}'s catalog includes {len(albums)} major albums and projects tracked on mama.stream with {_fmt_num(daily_s)} daily streams."},
                },
            ],
        },
    ])
    return _render_shell(
        title=f"{name} Discography: {song_total_cnt} Songs, Albums & Spotify Streams | mama.stream",
        description=f"{name} has {song_total_cnt} indexed songs and {len(albums)} albums on Spotify totaling {_fmt_num(total_s)} streams. Full discography, album counts & royalties (${est_payout:,.0f}).",
        canonical_path=f"/catalog/{a_slug}-discography",
        h1=f"{name} Discography & Catalog Streams",
        subtitle=f"{flag or '🎵'} {country or 'Global'} • {t_count or len(tracks)} indexed tracks • Updated daily",
        body_html=body,
        schema_json=schema,
        app_cta_hash=f"#artist/{urllib.parse.quote(name)}",
    )


# pSEO: /album/{artist_slug}/{album_slug} (e.g. /album/wizkid/made-in-lagos-streams)
@router.get("/album/{artist_slug}/{album_slug}", response_class=HTMLResponse, include_in_schema=False)
def seo_album_page(artist_slug: str, album_slug: str):
    clean_album = re.sub(r"-streams$", "", album_slug.lower()).strip("-")
    conn = _storage._get_connection()
    artist = _find_artist_by_slug(conn, artist_slug)
    artist_name_hint = artist[1] if artist else None

    if artist_name_hint:
        candidates = conn.execute(
            "SELECT title, artist_name, total_streams, daily_streams, release_year, cover_url FROM albums WHERE LOWER(artist_name) = LOWER(?) ORDER BY total_streams DESC",
            (artist_name_hint,),
        ).fetchall()
    else:
        candidates = conn.execute(
            "SELECT title, artist_name, total_streams, daily_streams, release_year, cover_url FROM albums WHERE total_streams >= 1000000 ORDER BY total_streams DESC LIMIT 10000"
        ).fetchall()

    matched = None
    fallback_cover = ""
    for row in candidates:
        if _slugify(row[0]).startswith(clean_album) and row[5] and not fallback_cover:
            fallback_cover = row[5]
        if _slugify(row[0]) == clean_album and (row[2] or 0) > 0 and (artist_name_hint or _slugify(row[1]) == artist_slug.lower()):
            matched = row
            break
    if not matched:
        for row in candidates:
            s_slug = _slugify(row[0])
            if (row[2] or 0) > 0 and s_slug.startswith(clean_album + "-") and (artist_name_hint or _slugify(row[1]) == artist_slug.lower()):
                matched = row
                break
    if not matched:
        for row in candidates:
            if _slugify(row[0]) == clean_album and (artist_name_hint or _slugify(row[1]) == artist_slug.lower()):
                matched = row
                break

    if not matched:
        guess_art = artist_name_hint or artist_slug.replace("-", " ").strip()
        try:
            from api.app import get_artist_discography
            disco = get_artist_discography(guess_art)
            if isinstance(disco, dict):
                d_art = disco.get("artist_name") or guess_art.title()
                for a in disco.get("albums") or []:
                    at = a.get("title") or ""
                    as_slug = _slugify(at)
                    if as_slug == clean_album or as_slug.startswith(clean_album + "-"):
                        matched = (at, d_art, int(a.get("total_streams") or 0), int(a.get("daily_streams") or 0), a.get("release_year") or "", a.get("cover_url") or "")
                        break
        except Exception:
            pass
    if not matched:
        try:
            import json as _json
            import urllib.request as _ureq
            q_alb = f"{clean_album.replace('-', ' ')} {artist_name_hint or artist_slug.replace('-', ' ')}".strip()
            dz_url = f"https://api.deezer.com/search/album?q={urllib.parse.quote(q_alb)}&limit=6"
            dz_req = _ureq.Request(dz_url, headers={"User-Agent": "Mozilla/5.0"})
            with _ureq.urlopen(dz_req, timeout=5) as resp:
                dz_data = _json.loads(resp.read().decode("utf-8", "ignore"))
            a_slug_clean = artist_slug.lower()
            for item in dz_data.get("data") or []:
                at = (item.get("title") or "").strip()
                dz_art = ((item.get("artist") or {}).get("name") or "").strip()
                dz_art_slug = _slugify(dz_art)
                at_slug = _slugify(at)
                if at and (at_slug == clean_album or at_slug.startswith(clean_album + "-") or clean_album in at_slug) and (not dz_art_slug or a_slug_clean in dz_art_slug or dz_art_slug in a_slug_clean):
                    matched = (at, dz_art or (artist_name_hint or artist_slug.replace("-", " ").title()), 0, 0, "", item.get("cover_big") or item.get("cover_medium") or "")
                    break
        except Exception:
            pass

    if not matched:
        conn.close()
        raise HTTPException(status_code=404, detail="Album not found")

    title, art_name, total_s, daily_s, year, cover_url = matched
    if not cover_url and fallback_cover:
        cover_url = fallback_cover
    a_slug = _slugify(art_name)
    more_albums = conn.execute(
        """
        SELECT title, total_streams, daily_streams
        FROM (
            SELECT title, total_streams, daily_streams,
                   ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY total_streams DESC) as rn
            FROM albums WHERE LOWER(artist_name) = LOWER(?) AND LOWER(title) != LOWER(?)
        ) WHERE rn = 1
        ORDER BY total_streams DESC LIMIT 10
        """,
        (art_name, title),
    ).fetchall()
    conn.close()

    est_payout = int((total_s or 0) * 0.0038)
    more_html = "".join(
        f"<tr><td><a href='/album/{a_slug}/{_slugify(m[0])}-streams'><strong>{html_lib.escape(m[0])}</strong></a></td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(m[1])}</td>"
        f"<td class='num'>+{_fmt_num(m[2])}</td></tr>"
        for m in more_albums
    )
    cover_block = (
        f'<img src="{html_lib.escape(cover_url)}" alt="{html_lib.escape(title)}" style="width:120px; height:120px; border-radius:12px; object-fit:cover;">'
        if cover_url else ""
    )
    body = f"""
    <div class="card" style="display:flex; gap:18px; align-items:center; flex-wrap:wrap;">
      {cover_block}
      <div style="flex:1; min-width:240px;">
        <div class="stat-grid" style="margin-bottom:0;">
          <div class="stat-box"><div class="stat-label">Total Album Streams</div><div class="stat-val">{_fmt_num(total_s)}</div></div>
          <div class="stat-box"><div class="stat-label">Daily Streams</div><div class="stat-val" style="color:var(--blue);">+{_fmt_num(daily_s)}</div></div>
          <div class="stat-box"><div class="stat-label">Est. Album Royalties</div><div class="stat-val">${est_payout:,.0f}</div></div>
        </div>
      </div>
    </div>
    <p>
      <a class="nav-pill" href="/artist/{a_slug}-spotify-streams">Artist: {html_lib.escape(art_name)}</a>
      <a class="nav-pill" href="/catalog/{a_slug}-discography">Full {html_lib.escape(art_name)} Catalog</a>
      <a class="nav-pill" href="/most-streamed-albums-on-spotify">All Top Albums</a>
    </p>
    <div class="card">
      <h2 style="margin-top:0;">More Albums by {html_lib.escape(art_name)}</h2>
      <table>
        <thead><tr><th>Album</th><th class="num">Total Streams</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{more_html or '<tr><td colspan="3">Explore full discography above.</td></tr>'}</tbody>
      </table>
    </div>"""
    import json as _json
    schema = _json.dumps({
        "@context": "https://schema.org",
        "@type": "MusicAlbum",
        "name": title,
        "byArtist": {"@type": "MusicGroup", "name": art_name},
        "url": f"https://mama.stream/album/{a_slug}/{_slugify(title)}-streams",
    })
    return _render_shell(
        title=f"{title} by {art_name} — Spotify Streams & Royalties | mama.stream",
        description=f"{title} by {art_name} has {_fmt_num(total_s)} Spotify streams (+{_fmt_num(daily_s)} daily) and an estimated ${est_payout:,.0f} in streaming royalties.",
        canonical_path=f"/album/{a_slug}/{_slugify(title)}-streams",
        h1=f"{title} — Spotify Album Streams",
        subtitle=f"By {art_name}" + (f" • Released {year}" if year else "") + " • Updated daily",
        body_html=body,
        schema_json=schema,
        app_cta_hash=f"#artist/{urllib.parse.quote(art_name)}",
    )


# pSEO: /song/{artist_slug}/{song_slug} (e.g. /song/the-weeknd/blinding-lights-streams)
@router.get("/song/{artist_slug}/{song_slug}", response_class=HTMLResponse, include_in_schema=False)
def seo_song_page(artist_slug: str, song_slug: str):
    clean_song = re.sub(r"-streams$", "", song_slug.lower()).strip("-")
    conn = _storage._get_connection()
    artist = _find_artist_by_slug(conn, artist_slug)
    artist_name_hint = artist[1] if artist else None

    if artist_name_hint:
        candidates = conn.execute(
            "SELECT title, artist_name, total_streams, daily_streams FROM tracks WHERE LOWER(artist_name) = LOWER(?) ORDER BY total_streams DESC",
            (artist_name_hint,),
        ).fetchall()
    else:
        candidates = conn.execute(
            "SELECT title, artist_name, total_streams, daily_streams FROM tracks WHERE total_streams >= 5000000 ORDER BY total_streams DESC LIMIT 20000"
        ).fetchall()

    matched = None
    for row in candidates:
        if _slugify(row[0]) == clean_song and (artist_name_hint or _slugify(row[1]) == artist_slug.lower()):
            matched = row
            break
    if not matched:
        for row in candidates:
            s_slug = _slugify(row[0])
            if s_slug.startswith(clean_song + "-") and (artist_name_hint or _slugify(row[1]) == artist_slug.lower()):
                matched = row
                break

    if not matched:
        guess_art = artist_name_hint or artist_slug.replace("-", " ").strip()
        try:
            from api.app import get_artist_discography
            disco = get_artist_discography(guess_art)
            if isinstance(disco, dict):
                d_art = disco.get("artist_name") or guess_art.title()
                for s in disco.get("songs") or []:
                    st = s.get("title") or ""
                    ss_slug = _slugify(st)
                    if ss_slug == clean_song or ss_slug.startswith(clean_song + "-"):
                        matched = (st, d_art, int(s.get("total_streams") or 0), int(s.get("daily_streams") or 0))
                        break
        except Exception:
            pass
    if not matched:
        try:
            import json as _json
            import urllib.request as _ureq
            q_sng = f"{clean_song.replace('-', ' ')} {artist_name_hint or artist_slug.replace('-', ' ')}".strip()
            dz_url = f"https://api.deezer.com/search/track?q={urllib.parse.quote(q_sng)}&limit=6"
            dz_req = _ureq.Request(dz_url, headers={"User-Agent": "Mozilla/5.0"})
            with _ureq.urlopen(dz_req, timeout=5) as resp:
                dz_data = _json.loads(resp.read().decode("utf-8", "ignore"))
            a_slug_clean = artist_slug.lower()
            for item in dz_data.get("data") or []:
                st = (item.get("title") or "").strip()
                dz_art = ((item.get("artist") or {}).get("name") or "").strip()
                dz_art_slug = _slugify(dz_art)
                st_slug = _slugify(st)
                if st and (st_slug == clean_song or st_slug.startswith(clean_song + "-") or clean_song in st_slug) and (not dz_art_slug or a_slug_clean in dz_art_slug or dz_art_slug in a_slug_clean):
                    matched = (st, dz_art or (artist_name_hint or artist_slug.replace("-", " ").title()), 0, 0)
                    break
        except Exception:
            pass

    if not matched:
        conn.close()
        raise HTTPException(status_code=404, detail="Song not found")

    title, art_name, total_s, daily_s = matched
    a_slug = _slugify(art_name)
    more_songs = conn.execute(
        """
        SELECT title, total_streams, daily_streams
        FROM (
            SELECT title, total_streams, daily_streams,
                   ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY total_streams DESC) as rn
            FROM tracks WHERE LOWER(artist_name) = LOWER(?) AND LOWER(title) != LOWER(?)
        ) WHERE rn = 1
        ORDER BY total_streams DESC LIMIT 15
        """,
        (art_name, title),
    ).fetchall()
    conn.close()

    total_s = total_s or 0
    daily_s = daily_s or 0
    est_payout = int(total_s * 0.0038)
    riaa_units = total_s // 150
    yearly_proj = daily_s * 365
    artist_total = artist[6] if artist and artist[6] else 0
    catalog_pct = round((total_s / artist_total) * 100, 1) if artist_total > 0 else 0.0

    if riaa_units >= 10_000_000:
        riaa_badge = f"💎 Diamond ({riaa_units // 1_000_000}M units)"
    elif riaa_units >= 1_000_000:
        riaa_badge = f"💿 {riaa_units // 1_000_000}x Platinum"
    elif riaa_units >= 500_000:
        riaa_badge = "🥇 Gold Eligible"
    else:
        riaa_badge = f"{_fmt_num(riaa_units)} RIAA units"

    if total_s >= 1_000_000_000:
        milestone_txt = "💎 Billions Club (1B+)"
    elif daily_s > 0:
        days_left = max(1, int((1_000_000_000 - total_s) / daily_s))
        milestone_txt = f"~{days_left:,} days to 1B"
    else:
        milestone_txt = "100M+ Hit" if total_s >= 100_000_000 else "Tracking Active"

    more_html = "".join(
        f"<tr><td><a href='/song/{a_slug}/{_slugify(m[0])}-streams'><strong>{html_lib.escape(m[0])}</strong></a></td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(m[1])}</td>"
        f"<td class='num'>+{_fmt_num(m[2])}</td></tr>"
        for m in more_songs
    )
    body = f"""
    <div class="stat-grid">
      <div class="stat-box"><div class="stat-label">Total Spotify Streams</div><div class="stat-val">{_fmt_num(total_s)}</div></div>
      <div class="stat-box"><div class="stat-label">Daily Streams</div><div class="stat-val" style="color:var(--blue);">+{_fmt_num(daily_s)}</div></div>
      <div class="stat-box"><div class="stat-label">Est. Song Royalties</div><div class="stat-val">${est_payout:,.0f}</div></div>
      <div class="stat-box"><div class="stat-label">RIAA / 1B Status</div><div class="stat-val" style="color:#fff; font-size:1.05rem;">{riaa_badge}</div></div>
    </div>
    <p>
      <a class="nav-pill" href="/artist/{a_slug}-spotify-streams">Artist: {html_lib.escape(art_name)}</a>
      <a class="nav-pill" href="/catalog/{a_slug}-discography">Full {html_lib.escape(art_name)} Catalog</a>
      <a class="nav-pill" href="/how-many-streams-to-go-platinum">RIAA Platinum Calculator</a>
    </p>
    <div class="card">
      <h2 style="margin-top:0;">Track Performance &amp; Royalty Analysis</h2>
      <p><strong>{html_lib.escape(title)}</strong> by <strong>{html_lib.escape(art_name)}</strong> has accumulated <strong>{_fmt_num(total_s)} Spotify streams</strong>{f' (representing {catalog_pct}% of {html_lib.escape(art_name)}&rsquo;s total tracked catalog)' if catalog_pct > 0 else ''}. Under RIAA streaming conversion rules (150 streams = 1 unit), this equals <strong>{_fmt_num(riaa_units)} equivalent units</strong> ({riaa_badge}).</p>
      <p>With <strong>+{_fmt_num(daily_s)} daily streams</strong>, the track is projected to gain ~<strong>{_fmt_compact(yearly_proj)}</strong> additional streams over the next year and has generated an estimated <strong>${est_payout:,.0f} USD</strong> in gross Spotify royalties ({milestone_txt}).</p>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">More Songs by {html_lib.escape(art_name)}</h2>
      <table>
        <thead><tr><th>Song Title</th><th class="num">Total Streams</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{more_html or '<tr><td colspan="3">Explore full catalog above.</td></tr>'}</tbody>
      </table>
    </div>"""
    import json as _json
    schema = _json.dumps([
        {
            "@context": "https://schema.org",
            "@type": "MusicRecording",
            "name": title,
            "byArtist": {"@type": "MusicGroup", "name": art_name},
            "url": f"https://mama.stream/song/{a_slug}/{_slugify(title)}-streams",
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": f"How many Spotify streams does {title} by {art_name} have?",
                    "acceptedAnswer": {"@type": "Answer", "text": f"{title} by {art_name} has {_fmt_num(total_s)} total Spotify streams and gains {_fmt_num(daily_s)} streams per day."},
                },
                {
                    "@type": "Question",
                    "name": f"How much money has {title} made on Spotify?",
                    "acceptedAnswer": {"@type": "Answer", "text": f"At Spotify's $0.0038 average per-stream rate, {_fmt_num(total_s)} streams generates roughly ${est_payout:,.0f} USD."},
                },
            ],
        },
    ])
    return _render_shell(
        title=f"{title} by {art_name} — Live Spotify Stream Count | mama.stream",
        description=f"{title} by {art_name} has {_fmt_num(total_s)} total Spotify streams (+{_fmt_num(daily_s)} daily) and ~${est_payout:,.0f} in estimated royalties.",
        canonical_path=f"/song/{a_slug}/{_slugify(title)}-streams",
        h1=f"{title} — Spotify Stream Count",
        subtitle=f"By {art_name} • {milestone_txt} • Updated daily on mama.stream",
        body_html=body,
        schema_json=schema,
        app_cta_hash=f"#artist/{urllib.parse.quote(art_name)}",
    )


@router.get("/spotify-wrapped-2026", response_class=HTMLResponse, include_in_schema=False)
def seo_spotify_wrapped_2026():
    conn = _storage._get_connection()
    top_artists = conn.execute(
        "SELECT name, country, flag, total_streams, daily_streams, monthly_listeners FROM artists WHERE total_streams > 0 ORDER BY total_streams DESC LIMIT 20"
    ).fetchall()
    top_songs = conn.execute(
        """
        SELECT title, artist_name, total_streams, daily_streams
        FROM (
            SELECT title, artist_name, total_streams, daily_streams,
                   ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY daily_streams DESC) as rn
            FROM tracks
            WHERE daily_streams > 0 AND title NOT LIKE '%White Noise%'
        ) WHERE rn = 1
        ORDER BY daily_streams DESC LIMIT 20
        """
    ).fetchall()
    top_african = conn.execute(
        "SELECT name, country, flag, total_streams, daily_streams FROM artists WHERE is_african = 1 AND total_streams > 0 ORDER BY total_streams DESC LIMIT 10"
    ).fetchall()
    conn.close()

    art_rows = "".join(
        f"<tr><td>{i}</td><td>{html_lib.escape(a[2] or '🎵')} <a href='/artist/{_slugify(a[0])}-spotify-streams'><strong>{html_lib.escape(a[0])}</strong></a></td>"
        f"<td>{html_lib.escape(a[1] or 'Global')}</td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(a[3])}</td>"
        f"<td class='num'>${int((a[3] or 0) * 0.0038):,.0f}</td></tr>"
        for i, a in enumerate(top_artists, 1)
    )
    song_rows = "".join(
        f"<tr><td>{i}</td><td><a href='/song/{_slugify(s[1])}/{_slugify(s[0])}-streams'><strong>{html_lib.escape(s[0])}</strong></a></td>"
        f"<td><a href='/artist/{_slugify(s[1])}-spotify-streams'>{html_lib.escape(s[1])}</a></td>"
        f"<td class='num' style='color:var(--blue); font-weight:700;'>+{_fmt_num(s[3])}/day</td>"
        f"<td class='num'>{_fmt_num(s[2])}</td></tr>"
        for i, s in enumerate(top_songs, 1)
    )
    afr_rows = "".join(
        f"<tr><td>{i}</td><td>{html_lib.escape(a[2] or '🌍')} <a href='/artist/{_slugify(a[0])}-spotify-streams'><strong>{html_lib.escape(a[0])}</strong></a></td>"
        f"<td>{html_lib.escape(a[1] or 'Africa')}</td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(a[3])}</td></tr>"
        for i, a in enumerate(top_african, 1)
    )
    body = f"""
    <div class="stat-grid">
      <div class="stat-box"><div class="stat-label">#1 Global Catalog</div><div class="stat-val">{html_lib.escape(top_artists[0][0]) if top_artists else 'Drake'}</div></div>
      <div class="stat-box"><div class="stat-label">#1 Daily Viral Track</div><div class="stat-val" style="color:var(--blue); font-size:1.1rem;">{html_lib.escape(top_songs[0][0][:28]) if top_songs else 'Blinding Lights'}</div></div>
      <div class="stat-box"><div class="stat-label">#1 African Giant</div><div class="stat-val">{html_lib.escape(top_african[0][0]) if top_african else 'Wizkid'}</div></div>
      <div class="stat-box"><div class="stat-label">Check Your Artists</div><div class="stat-val" style="font-size:1rem;"><a href="/spotify-stream-counter">Open Stream Counter →</a></div></div>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">Spotify Wrapped 2026: Top 20 Global Artists &amp; Est. Payouts</h2>
      <table>
        <thead><tr><th>#</th><th>Artist</th><th>Country</th><th class="num">Total Streams</th><th class="num">Est. Royalties</th></tr></thead>
        <tbody>{art_rows}</tbody>
      </table>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">Hottest Songs Right Now (Daily Velocity)</h2>
      <table>
        <thead><tr><th>#</th><th>Song</th><th>Artist</th><th class="num">Daily Streams</th><th class="num">Total Streams</th></tr></thead>
        <tbody>{song_rows}</tbody>
      </table>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">Top 10 African Artists — 2026 Wrapped Data</h2>
      <table>
        <thead><tr><th>#</th><th>Artist</th><th>Country</th><th class="num">Total Streams</th></tr></thead>
        <tbody>{afr_rows}</tbody>
      </table>
    </div>"""
    import json as _json
    schema = _json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": "Who are the most streamed artists on Spotify Wrapped 2026?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": f"Leading global Spotify catalogs in 2026 include {top_artists[0][0] if top_artists else 'Drake'}, {top_artists[1][0] if len(top_artists) > 1 else 'Taylor Swift'}, and {top_artists[2][0] if len(top_artists) > 2 else 'Bad Bunny'}."
                }
            },
            {
                "@type": "Question",
                "name": "How do I check my favorite artist's Spotify Wrapped stream count?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "Use mama.stream's live Spotify Stream Counter to search any artist, album, or song for exact stream counts and estimated royalty payouts."
                }
            }
        ]
    })
    return _render_shell(
        title="Spotify Wrapped 2026 — Global Top Artists, Songs & Live Stream Stats | mama.stream",
        description="Explore Spotify Wrapped 2026 live data: top streamed global & African artists, viral songs, estimated royalty payouts, and live stream counters.",
        canonical_path="/spotify-wrapped-2026",
        h1="Spotify Wrapped 2026 — Live Streaming Recap",
        subtitle="Real-time global & African artist rankings, viral songs, and estimated Spotify payouts.",
        body_html=body,
        schema_json=schema,
        app_cta_hash="#grid",
    )


@router.get("/how-to-see-spotify-wrapped", response_class=HTMLResponse, include_in_schema=False)
def seo_how_to_see_wrapped():
    body = """
    <div class="card">
      <h2 style="margin-top:0;">How to See Your Spotify Wrapped 2026 (Step-by-Step)</h2>
      <ol style="padding-left:20px; line-height:1.9;">
        <li><strong>Update the Spotify App:</strong> Open the App Store (iOS) or Google Play Store (Android) and make sure Spotify is on the latest version.</li>
        <li><strong>Open the Home Tab:</strong> Tap the <strong>Wrapped</strong> pill at the top of the Spotify Home screen (or search <code>spotify:wrapped</code> in the Spotify search bar).</li>
        <li><strong>Visit the Web Link:</strong> Go to <code>open.spotify.com/wrapped</code> while signed into your Spotify account.</li>
        <li><strong>Check Live Global &amp; Artist Stats Anytime:</strong> Want to see exact stream counts, monthly listeners, and royalty earnings for your #1 Wrapped artist? Search them on <a href="/spotify-stream-counter"><strong>mama.stream Stream Counter</strong></a> or browse <a href="/spotify-wrapped-2026"><strong>Spotify Wrapped 2026 Live Rankings</strong></a>.</li>
      </ol>
    </div>
    <div class="stat-grid">
      <div class="stat-box"><div class="stat-label">2026 Wrapped Hub</div><div class="stat-val" style="font-size:1.1rem;"><a href="/spotify-wrapped-2026">View Top Artists →</a></div></div>
      <div class="stat-box"><div class="stat-label">Check Any Song</div><div class="stat-val" style="font-size:1.1rem;"><a href="/spotify-stream-counter">Stream Counter →</a></div></div>
      <div class="stat-box"><div class="stat-label">Royalty Earnings</div><div class="stat-val" style="font-size:1.1rem;"><a href="/spotify-royalty-calculator">Payout Calculator →</a></div></div>
    </div>"""
    import json as _json
    schema = _json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": "How do I see my Spotify Wrapped 2026?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "Update your Spotify mobile app, tap the Wrapped tab on the Home screen or search spotify:wrapped, or visit open.spotify.com/wrapped."
                }
            },
            {
                "@type": "Question",
                "name": "Why is my Spotify Wrapped not showing up?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "If Wrapped is missing, update your Spotify app, clear cache, or open open.spotify.com/wrapped directly in your mobile browser."
                }
            }
        ]
    })
    return _render_shell(
        title="How to See Spotify Wrapped 2026 (Mobile & Desktop Guide) | mama.stream",
        description="Step-by-step guide on how to see your Spotify Wrapped 2026, fix missing Wrapped stories, and check live stream counts for your top artists.",
        canonical_path="/how-to-see-spotify-wrapped",
        h1="How to See Spotify Wrapped 2026",
        subtitle="Quick steps to open your 2026 Wrapped recap + live stream counts for your top artists.",
        body_html=body,
        schema_json=schema,
        app_cta_hash="#grid",
    )


@router.get("/apple-music-wrapped-2026", response_class=HTMLResponse, include_in_schema=False)
def seo_apple_music_wrapped_2026():
    conn = _storage._get_connection()
    top_artists = conn.execute(
        "SELECT name, country, flag, total_streams, daily_streams FROM artists WHERE total_streams > 0 ORDER BY total_streams DESC LIMIT 15"
    ).fetchall()
    conn.close()
    art_rows = "".join(
        f"<tr><td>{i}</td><td>{html_lib.escape(a[2] or '🎵')} <a href='/artist/{_slugify(a[0])}-spotify-streams'><strong>{html_lib.escape(a[0])}</strong></a></td>"
        f"<td>{html_lib.escape(a[1] or 'Global')}</td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(a[3])}</td>"
        f"<td class='num'>+{_fmt_num(a[4])}/day</td></tr>"
        for i, a in enumerate(top_artists, 1)
    )
    body = f"""
    <div class="card">
      <h2 style="margin-top:0;">How to See Your Apple Music Replay 2026 (&ldquo;Apple Music Wrapped&rdquo;)</h2>
      <ol style="padding-left:20px; line-height:1.9;">
        <li><strong>Open Apple Music Replay on the Web:</strong> Visit <code>replay.music.apple.com</code> and sign in with the Apple ID linked to your Apple Music subscription.</li>
        <li><strong>View in the Apple Music App:</strong> Open the <strong>Home</strong> tab in Apple Music on iPhone, iPad, or Android and scroll down to <strong>Replay: Your Top Music</strong>.</li>
        <li><strong>Compare Your Top Artists Live:</strong> See how your #1 Apple Music Replay artists rank globally in total streams and daily velocity on <a href="/spotify-top-artists"><strong>mama.stream Global Charts</strong></a> or <a href="/spotify-wrapped-2026"><strong>2026 Wrapped Live Recap</strong></a>.</li>
      </ol>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">Top 15 Global Artists Dominating Streaming in 2026</h2>
      <table>
        <thead><tr><th>#</th><th>Artist</th><th>Country</th><th class="num">Total Streams</th><th class="num">Daily Velocity</th></tr></thead>
        <tbody>{art_rows}</tbody>
      </table>
    </div>"""
    import json as _json
    schema = _json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": "Does Apple Music have a Wrapped?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "Yes — Apple Music's version of Wrapped is called Apple Music Replay. You can view your 2026 Replay at replay.music.apple.com or in the Home tab of the Apple Music app."
                }
            },
            {
                "@type": "Question",
                "name": "How do I see my Apple Music Replay 2026?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "Go to replay.music.apple.com and sign in with your Apple ID, or open the Home tab in Apple Music and scroll to Replay."
                }
            }
        ]
    })
    return _render_shell(
        title="Apple Music Wrapped 2026 (Apple Music Replay) — How to See It & Top Artists | mama.stream",
        description="How to see Apple Music Wrapped (Apple Music Replay 2026) step-by-step, plus live global artist streaming rankings and daily velocity.",
        canonical_path="/apple-music-wrapped-2026",
        h1="Apple Music Wrapped 2026 (Apple Music Replay)",
        subtitle="How to open your 2026 Apple Music Replay recap + live global artist streaming stats.",
        body_html=body,
        schema_json=schema,
        app_cta_hash="#grid",
    )


@router.get("/kworb-alternative", response_class=HTMLResponse, include_in_schema=False)
def seo_kworb_alternative():
    conn = _storage._get_connection()
    top_artists = conn.execute(
        "SELECT name, country, flag, total_streams, monthly_listeners, daily_streams FROM artists WHERE total_streams > 0 ORDER BY total_streams DESC LIMIT 25"
    ).fetchall()
    conn.close()
    art_rows = "".join(
        f"<tr><td>{i}</td><td>{html_lib.escape(a[2] or '🎵')} <a href='/artist/{_slugify(a[0])}-spotify-streams'><strong>{html_lib.escape(a[0])}</strong></a></td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(a[3])}</td>"
        f"<td class='num'>{_fmt_num(a[4]) if a[4] else '-'}</td>"
        f"<td class='num'>+{_fmt_num(a[5])}</td></tr>"
        for i, a in enumerate(top_artists, 1)
    )
    body = f"""
    <div class="card">
      <h2 style="margin-top:0;">Why mama.stream Is the Best Modern Kworb Alternative</h2>
      <table>
        <thead><tr><th>Feature</th><th>Traditional Kworb</th><th>mama.stream</th></tr></thead>
        <tbody>
          <tr><td><strong>Mobile-Friendly UI &amp; Dark/Light Mode</strong></td><td>Plain desktop HTML tables</td><td style="color:var(--green); font-weight:700;">✓ Built for mobile &amp; desktop</td></tr>
          <tr><td><strong>Instant Artist, Album &amp; Song Search</strong></td><td>Manual Ctrl+F per page</td><td style="color:var(--green); font-weight:700;">✓ Live search across 510K+ tracks</td></tr>
          <tr><td><strong>Monthly Listeners + YouTube Views</strong></td><td>Separate pages / missing YouTube</td><td style="color:var(--green); font-weight:700;">✓ Combined Spotify + YouTube analytics</td></tr>
          <tr><td><strong>Spotify Royalty Payout Calculator</strong></td><td>Not included</td><td style="color:var(--green); font-weight:700;">✓ Built-in USD &amp; local payout estimator</td></tr>
          <tr><td><strong>Head-to-Head Artist Compare</strong></td><td>Not included</td><td style="color:var(--green); font-weight:700;">✓ Live VS stream velocity showdown</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2 style="margin-top:0;">Live Top 25 Global Spotify Artists (Updated Daily)</h2>
      <table>
        <thead><tr><th>#</th><th>Artist</th><th class="num">Total Streams</th><th class="num">Monthly Listeners</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{art_rows}</tbody>
      </table>
    </div>"""
    import json as _json
    schema = _json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": "What is the best alternative to Kworb for Spotify stats?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "mama.stream is a fast, mobile-friendly Kworb alternative featuring live Spotify and YouTube stream counts, monthly listeners, a royalty calculator, and head-to-head artist comparisons across 3,000+ artists."
                }
            }
        ]
    })
    return _render_shell(
        title="Best Kworb Alternative (2026) — Live Spotify Charts, Streams & Analytics | mama.stream",
        description="Looking for a modern Kworb alternative? Track live Spotify streams, monthly listeners, YouTube views, Billions Club, and royalty payouts on mama.stream.",
        canonical_path="/kworb-alternative",
        h1="The Modern Kworb Alternative for Spotify Analytics",
        subtitle="All the daily Kworb stream tracking you rely on — upgraded with instant search, mobile UI, YouTube stats, and royalty estimates.",
        body_html=body,
        schema_json=schema,
        app_cta_hash="#grid",
    )


def _curated_artists_page(names: List[str], title: str, description: str, path: str, h1: str, sub: str, app_hash: str) -> str:
    conn = _storage._get_connection()
    ph = ",".join(["?"] * len(names))
    rows = conn.execute(
        f"""
        SELECT name, country, flag, total_streams, monthly_listeners, daily_streams
        FROM (
            SELECT name, country, flag, total_streams, monthly_listeners, daily_streams,
                   ROW_NUMBER() OVER (PARTITION BY LOWER(name) ORDER BY total_streams DESC) as rn
            FROM artists
            WHERE name IN ({ph}) AND total_streams > 0
        ) WHERE rn = 1
        ORDER BY total_streams DESC
        """,
        names,
    ).fetchall()
    conn.close()
    tr_html = "".join(
        f"<tr><td>{i}</td><td>{html_lib.escape(r[2] or '🎵')} <a href='/artist/{_slugify(r[0])}-spotify-streams'><strong>{html_lib.escape(r[0])}</strong></a></td>"
        f"<td>{html_lib.escape(r[1] or 'Global')}</td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>{_fmt_num(r[3])}</td>"
        f"<td class='num'>{_fmt_num(r[4]) if r[4] else '-'}</td>"
        f"<td class='num'>+{_fmt_num(r[5])}</td></tr>"
        for i, r in enumerate(rows, 1)
    )
    body = f"""
    <div class="card">
      <table>
        <thead><tr><th>#</th><th>Artist</th><th>Country</th><th class="num">Total Streams</th><th class="num">Monthly Listeners</th><th class="num">Daily Streams</th></tr></thead>
        <tbody>{tr_html}</tbody>
      </table>
    </div>"""
    return _render_shell(
        title=title, description=description, canonical_path=path,
        h1=h1, subtitle=sub, body_html=body, app_cta_hash=app_hash,
    )


@router.get("/spotify-global-top-100", response_class=HTMLResponse, include_in_schema=False)
def seo_global_top_100():
    conn = _storage._get_connection()
    rows = conn.execute(
        """
        SELECT title, artist_name, total_streams, daily_streams
        FROM (
            SELECT title, artist_name, total_streams, daily_streams,
                   ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY daily_streams DESC) as rn
            FROM tracks
            WHERE daily_streams > 0 AND title NOT LIKE '%White Noise%'
        ) WHERE rn = 1
        ORDER BY daily_streams DESC LIMIT 100
        """
    ).fetchall()
    conn.close()
    tr_html = "".join(
        f"<tr><td>{i}</td><td><a href='/song/{_slugify(r[1])}/{_slugify(r[0])}-streams'><strong>{html_lib.escape(r[0])}</strong></a></td>"
        f"<td><a href='/artist/{_slugify(r[1])}-spotify-streams'>{html_lib.escape(r[1])}</a></td>"
        f"<td class='num' style='color:var(--blue); font-weight:700;'>+{_fmt_num(r[3])}</td>"
        f"<td class='num' style='color:var(--green);'>{_fmt_num(r[2])}</td></tr>"
        for i, r in enumerate(rows, 1)
    )
    body = f"""
    <div class="card">
      <table>
        <thead><tr><th>#</th><th>Song</th><th>Artist</th><th class="num">Daily Streams</th><th class="num">Total Streams</th></tr></thead>
        <tbody>{tr_html}</tbody>
      </table>
    </div>"""
    return _render_shell(
        title="Spotify Global Top 100 Chart Today (Live Daily Streams) | mama.stream",
        description="Live Spotify Global Top 100 chart ranked by daily streaming velocity and total cumulative streams.",
        canonical_path="/spotify-global-top-100",
        h1="Spotify Global Top 100 Chart",
        subtitle="Top 100 tracks worldwide ranked by live daily Spotify streams.",
        body_html=body,
        app_cta_hash="#country-charts",
    )


@router.get("/billboard-hot-100-spotify", response_class=HTMLResponse, include_in_schema=False)
def seo_billboard_hot_100_spotify():
    conn = _storage._get_connection()
    rows = conn.execute(
        """
        SELECT t.title, t.artist_name, t.total_streams, t.daily_streams
        FROM (
            SELECT title, artist_name, total_streams, daily_streams,
                   ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY daily_streams DESC) as rn
            FROM tracks
            WHERE daily_streams > 100000 AND title NOT LIKE '%White Noise%'
        ) t WHERE t.rn = 1
        ORDER BY t.daily_streams DESC LIMIT 100
        """
    ).fetchall()
    conn.close()
    tr_html = "".join(
        f"<tr><td>{i}</td><td><a href='/song/{_slugify(r[1])}/{_slugify(r[0])}-streams'><strong>{html_lib.escape(r[0])}</strong></a></td>"
        f"<td><a href='/artist/{_slugify(r[1])}-spotify-streams'>{html_lib.escape(r[1])}</a></td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>+{_fmt_num(r[3])}/day</td>"
        f"<td class='num'>{_fmt_num(r[2])}</td></tr>"
        for i, r in enumerate(rows, 1)
    )
    body = f"""
    <div class="card">
      <table>
        <thead><tr><th>#</th><th>Track</th><th>Artist</th><th class="num">Daily Streams</th><th class="num">Total Streams</th></tr></thead>
        <tbody>{tr_html}</tbody>
      </table>
    </div>"""
    return _render_shell(
        title="Billboard Hot 100 Spotify Streams — Top Trending Songs | mama.stream",
        description="Track live Spotify daily streams and total plays for the biggest songs driving the Billboard Hot 100.",
        canonical_path="/billboard-hot-100-spotify",
        h1="Hot 100 Spotify Streaming Tracker",
        subtitle="Real-time daily streaming velocity behind today's biggest global chart hits.",
        body_html=body,
        app_cta_hash="#country-charts",
    )


@router.get("/youtube-music-charts", response_class=HTMLResponse, include_in_schema=False)
def seo_youtube_music_charts():
    import json as _json
    from scraper.config import DATA_DIR
    yt_path = DATA_DIR / "youtube_cache.json"
    entries = []
    if yt_path.exists():
        try:
            raw = _json.loads(yt_path.read_text(encoding="utf-8"))
            for name, info in raw.items():
                if isinstance(info, dict) and info.get("view_count"):
                    entries.append((
                        name,
                        int(info.get("view_count") or 0),
                        int(info.get("subscriber_count") or 0),
                        int(info.get("video_count") or 0),
                    ))
        except Exception:
            pass
    entries.sort(key=lambda x: x[1], reverse=True)
    tr_html = "".join(
        f"<tr><td>{i}</td><td><a href='/artist/{_slugify(e[0])}-spotify-streams'><strong>{html_lib.escape(e[0])}</strong></a></td>"
        f"<td class='num' style='color:#ef4444; font-weight:700;'>{_fmt_num(e[1])}</td>"
        f"<td class='num'>{_fmt_compact(e[2])}</td>"
        f"<td class='num'>{_fmt_num(e[3])}</td></tr>"
        for i, e in enumerate(entries[:60], 1)
    )
    body = f"""
    <div class="card">
      <table>
        <thead><tr><th>#</th><th>Artist Channel</th><th class="num">Total YouTube Views</th><th class="num">Subscribers</th><th class="num">Videos</th></tr></thead>
        <tbody>{tr_html or '<tr><td colspan="5">YouTube Music data syncing.</td></tr>'}</tbody>
      </table>
    </div>"""
    return _render_shell(
        title="YouTube Music Charts — Most Viewed Music Artists & Video Views | mama.stream",
        description="Live YouTube Music charts showing total official music video views, subscribers, and cross-platform Spotify comparison.",
        canonical_path="/youtube-music-charts",
        h1="YouTube Music Charts & Top Viewed Artists",
        subtitle="Official YouTube music video views and channel subscriber rankings.",
        body_html=body,
        app_cta_hash="#grid",
    )


@router.get("/spotify-vs-youtube-payouts", response_class=HTMLResponse, include_in_schema=False)
def seo_spotify_vs_youtube_payouts():
    tiers = [100_000, 1_000_000, 10_000_000, 100_000_000, 1_000_000_000]
    rows_html = "".join(
        f"<tr><td><strong>{_fmt_compact(t)}</strong> ({_fmt_num(t)})</td>"
        f"<td class='num' style='color:var(--green); font-weight:700;'>${t * 0.0038:,.0f}</td>"
        f"<td class='num' style='color:#ef4444; font-weight:700;'>${t * 0.0020:,.0f}</td>"
        f"<td class='num' style='color:var(--blue); font-weight:700;'>${t * 0.0075:,.0f}</td></tr>"
        for t in tiers
    )
    body = f"""
    <div class="card">
      <h2 style="margin-top:0;">Compare Streaming Payouts: Spotify vs YouTube vs Apple Music</h2>
      <div class="calc-box">
        <input type="number" id="cmp-streams" value="100000000" min="0" step="100000" aria-label="Number of streams">
      </div>
      <div class="stat-grid">
        <div class="stat-box"><div class="stat-label">Spotify (~$0.0038/stream)</div><div class="stat-val" id="p-sp">$380,000</div></div>
        <div class="stat-box"><div class="stat-label">YouTube (~$0.0020/view)</div><div class="stat-val" id="p-yt" style="color:#ef4444;">$200,000</div></div>
        <div class="stat-box"><div class="stat-label">Apple Music (~$0.0075/stream)</div><div class="stat-val" id="p-am" style="color:var(--blue);">$750,000</div></div>
      </div>
      <script>
        document.getElementById('cmp-streams').addEventListener('input', function() {{
          var s = parseFloat(this.value || 0);
          document.getElementById('p-sp').textContent = '$' + Math.round(s * 0.0038).toLocaleString();
          document.getElementById('p-yt').textContent = '$' + Math.round(s * 0.0020).toLocaleString();
          document.getElementById('p-am').textContent = '$' + Math.round(s * 0.0075).toLocaleString();
        }});
      </script>
    </div>
    <div class="card">
      <table>
        <thead><tr><th>Streams / Views</th><th class="num">Spotify</th><th class="num">YouTube Music</th><th class="num">Apple Music</th></tr></thead>
        <tbody>{rows_html}</tbody>
      </table>
    </div>"""
    return _render_shell(
        title="Spotify vs YouTube Payouts — How Much Does 100M Streams Pay? | mama.stream",
        description="Compare how much Spotify, YouTube Music, and Apple Music pay per 1M and 100M streams with our live payout calculator.",
        canonical_path="/spotify-vs-youtube-payouts",
        h1="Spotify vs YouTube vs Apple Music Payouts",
        subtitle="See how much 1M, 100M, and 1B streams pay across major platforms.",
        body_html=body,
        app_cta_hash="#calculator",
    )


@router.get("/how-many-streams-to-go-platinum", response_class=HTMLResponse, include_in_schema=False)
def seo_streams_to_go_platinum():
    body = """
    <div class="card">
      <h2 style="margin-top:0;">RIAA Streaming Certification Calculator (150 Streams = 1 Unit)</h2>
      <div class="calc-box">
        <input type="number" id="riaa-streams" value="150000000" min="0" step="1000000" aria-label="Spotify streams">
      </div>
      <div class="stat-grid">
        <div class="stat-box"><div class="stat-label">RIAA Equivalent Units</div><div class="stat-val" id="riaa-units">1,000,000</div></div>
        <div class="stat-box"><div class="stat-label">Certification Tier</div><div class="stat-val" id="riaa-tier" style="color:var(--blue);">💿 1x Platinum</div></div>
      </div>
      <script>
        document.getElementById('riaa-streams').addEventListener('input', function() {
          var s = parseFloat(this.value || 0);
          var units = Math.floor(s / 150);
          document.getElementById('riaa-units').textContent = units.toLocaleString();
          var tier = 'Below Gold';
          if (units >= 10000000) tier = '💎 Diamond (' + Math.floor(units / 1000000) + 'M)';
          else if (units >= 2000000) tier = '💿 ' + Math.floor(units / 1000000) + 'x Multi-Platinum';
          else if (units >= 1000000) tier = '💿 1x Platinum';
          else if (units >= 500000) tier = '🥇 Gold';
          document.getElementById('riaa-tier').textContent = tier;
        });
      </script>
    </div>
    <div class="card">
      <table>
        <thead><tr><th>RIAA Certification</th><th class="num">Units Required</th><th class="num">On-Demand Streams Needed (150:1)</th></tr></thead>
        <tbody>
          <tr><td><strong>🥇 Gold</strong></td><td class="num">500,000</td><td class="num" style="color:var(--green); font-weight:700;">75,000,000 (75M)</td></tr>
          <tr><td><strong>💿 Platinum</strong></td><td class="num">1,000,000</td><td class="num" style="color:var(--green); font-weight:700;">150,000,000 (150M)</td></tr>
          <tr><td><strong>💿 2x Multi-Platinum</strong></td><td class="num">2,000,000</td><td class="num" style="color:var(--green); font-weight:700;">300,000,000 (300M)</td></tr>
          <tr><td><strong>💎 Diamond</strong></td><td class="num">10,000,000</td><td class="num" style="color:var(--blue); font-weight:700;">1,500,000,000 (1.5B)</td></tr>
        </tbody>
      </table>
    </div>"""
    import json as _json
    schema = _json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [{
            "@type": "Question",
            "name": "How many Spotify streams does it take to go Platinum?",
            "acceptedAnswer": {
                "@type": "Answer",
                "text": "Under RIAA rules, 150 on-demand streams equal 1 unit. A song needs 150,000,000 streams to go Platinum (1M units) and 75,000,000 streams to go Gold."
            }
        }]
    })
    return _render_shell(
        title="How Many Streams to Go Platinum? (RIAA Gold, Platinum & Diamond Calculator) | mama.stream",
        description="Calculate exact Spotify streams needed for RIAA Gold (75M), Platinum (150M), and Diamond (1.5B) certifications.",
        canonical_path="/how-many-streams-to-go-platinum",
        h1="How Many Streams to Go Platinum?",
        subtitle="Official RIAA streaming-to-unit conversion calculator (150 streams = 1 unit).",
        body_html=body,
        schema_json=schema,
        app_cta_hash="#billions",
    )


@router.get("/most-streamed-female-artists-on-spotify", response_class=HTMLResponse, include_in_schema=False)
def seo_female_artists():
    return _curated_artists_page(
        names=[
            "Taylor Swift", "Ariana Grande", "Rihanna", "Billie Eilish", "Dua Lipa",
            "SZA", "Olivia Rodrigo", "Shakira", "Beyoncé", "Karol G", "Doja Cat",
            "Lana Del Rey", "Katy Perry", "Lady Gaga", "Sabrina Carpenter", "Adele",
            "Nicki Minaj", "Miley Cyrus", "Selena Gomez", "Tyla",
        ],
        title="Most Streamed Female Artists on Spotify (Live 2026) | mama.stream",
        description="Live ranking of the most streamed female artists on Spotify including Taylor Swift, Ariana Grande, Rihanna, Billie Eilish, and SZA.",
        path="/most-streamed-female-artists-on-spotify",
        h1="Most Streamed Female Artists on Spotify",
        sub="Global leaderboard of the top female streaming icons on Spotify.",
        app_hash="#artists",
    )


@router.get("/most-streamed-kpop-artists-on-spotify", response_class=HTMLResponse, include_in_schema=False)
def seo_kpop_artists():
    return _curated_artists_page(
        names=[
            "BTS", "BLACKPINK", "Jung Kook", "Jimin", "Stray Kids", "NewJeans",
            "TWICE", "LE SSERAFIM", "V", "Agust D", "SEVENTEEN", "ENHYPEN",
            "TXT", "TOMORROW X TOGETHER", "LISA", "JENNIE", "aespa", "IVE",
        ],
        title="Most Streamed K-Pop Artists on Spotify (Live 2026) | mama.stream",
        description="Live ranking of the most streamed K-Pop groups and soloists on Spotify including BTS, BLACKPINK, Jung Kook, Stray Kids, and NewJeans.",
        path="/most-streamed-kpop-artists-on-spotify",
        h1="Most Streamed K-Pop Artists on Spotify",
        sub="Top K-Pop groups and soloists ranked by total Spotify streams and daily velocity.",
        app_hash="#artists",
    )


@router.get("/spotify-viral-songs-today", response_class=HTMLResponse, include_in_schema=False)
def seo_viral_songs_today():
    conn = _storage._get_connection()
    rows = conn.execute(
        """
        SELECT title, artist_name, total_streams, daily_streams
        FROM (
            SELECT title, artist_name, total_streams, daily_streams,
                   ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY daily_streams DESC) as rn
            FROM tracks
            WHERE daily_streams >= 500000 AND title NOT LIKE '%White Noise%'
        ) WHERE rn = 1
        ORDER BY daily_streams DESC LIMIT 100
        """
    ).fetchall()
    conn.close()
    tr_html = "".join(
        f"<tr><td>{i}</td><td><a href='/song/{_slugify(r[1])}/{_slugify(r[0])}-streams'><strong>{html_lib.escape(r[0])}</strong></a></td>"
        f"<td><a href='/artist/{_slugify(r[1])}-spotify-streams'>{html_lib.escape(r[1])}</a></td>"
        f"<td class='num' style='color:#fb923c; font-weight:700;'>+{_fmt_num(r[3])}/day</td>"
        f"<td class='num'>{_fmt_num(r[2])}</td></tr>"
        for i, r in enumerate(rows, 1)
    )
    body = f"""
    <div class="card">
      <table>
        <thead><tr><th>#</th><th>Viral Track</th><th>Artist</th><th class="num">Daily Streams</th><th class="num">Total Streams</th></tr></thead>
        <tbody>{tr_html}</tbody>
      </table>
    </div>"""
    return _render_shell(
        title="Spotify Viral Songs Today — Fastest Growing Tracks | mama.stream",
        description="Live list of the fastest-growing viral songs on Spotify today ranked by daily streaming velocity.",
        canonical_path="/spotify-viral-songs-today",
        h1="Spotify Viral Songs Today",
        subtitle="Tracks gaining the highest daily streaming velocity worldwide.",
        body_html=body,
        app_cta_hash="#grid",
    )
