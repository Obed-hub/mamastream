import sys
import os
import uvicorn

def run_web(host: str = "127.0.0.1", port: int = 8000):
    """Starts the FastAPI Web Dashboard & REST API server."""
    print(f"\n=======================================================")
    print(f"🎵 Spotify & Kworb Live Scraper Web Dashboard")
    print(f"🌐 Access URL: http://{host}:{port}")
    print(f"📡 API Docs:   http://{host}:{port}/docs")
    print(f"=======================================================\n")
    uvicorn.run("api.app:app", host=host, port=port, reload=True)

def main():
    if len(sys.argv) > 1:
        cmd = sys.argv[1].lower()
        if cmd == "web":
            port = int(os.getenv("PORT", "8000"))
            host = os.getenv("HOST", "127.0.0.1")
            if len(sys.argv) > 2 and sys.argv[2].isdigit():
                port = int(sys.argv[2])
            run_web(host=host, port=port)
            return
        elif cmd in ("cli", "run"):
            from cli import cli
            # Shift argv so typer gets remaining arguments
            sys.argv.pop(1)
            cli()
            return
        elif cmd == "monitor":
            from cli import cli
            sys.argv = [sys.argv[0], "monitor"] + sys.argv[2:]
            cli()
            return

    # Default to CLI if args are provided, else show guidance
    if len(sys.argv) > 1:
        from cli import cli
        cli()
    else:
        print("""
🎵 Spotify & Kworb Live Stream Scraper

Usage:
  python main.py web [port]        Start the Live Web Dashboard & REST API (default: 8000)
  python main.py cli [command]     Run CLI commands (daily, weekly, artists, listeners, artist, track, monitor, african, african-milestones)
  python main.py monitor           Start continuous live chart monitoring loop

Examples:
  python main.py web 8000
  python main.py cli african --tracks 25
  python main.py cli african-milestones
  python main.py cli daily --country us --limit 15
  python main.py cli artists --limit 10
  python main.py cli listeners --limit 10
  python main.py cli artist 3TVXtAsR1Inumwj472S9r4
  python main.py cli export --type daily --country global --format csv
""")

if __name__ == "__main__":
    main()

