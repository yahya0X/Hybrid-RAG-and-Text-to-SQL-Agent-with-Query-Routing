"""One command to run everything: builds the web UI if it is missing or out of date, then starts the API.

    python -m src.serve            # http://127.0.0.1:8000
    python -m src.serve --open     # same, and opens the browser
"""
import argparse
import shutil
import subprocess
import threading
import webbrowser
from pathlib import Path

import uvicorn

UI_DIR = Path("ui")
# The files a build is made from. If any is newer than the last build, the UI is rebuilt.
UI_SOURCES = ["src", "public", "index.html", "package.json", "package-lock.json", "vite.config.ts"]


def say(message: str) -> None:
    """print, but shown at once: without flush, Python holds the text back when the output is not a terminal
    (a log file, Docker), and npm's own output would appear before it."""
    print(message, flush=True)


def newest_change(paths: list[Path]) -> float:
    """The latest modification time among these files and everything inside these folders (0 if none exist)."""
    times = [0.0]
    for path in paths:
        if path.is_dir():
            times += [f.stat().st_mtime for f in path.rglob("*") if f.is_file()]
        elif path.exists():
            times.append(path.stat().st_mtime)
    return max(times)


def ui_is_stale(ui_dir: Path = UI_DIR) -> bool:
    """True when ui/dist is missing, or when a source file changed after the last build."""
    built = ui_dir / "dist" / "index.html"
    if not built.exists():
        return True
    return newest_change([ui_dir / name for name in UI_SOURCES]) > built.stat().st_mtime


def build_ui(ui_dir: Path = UI_DIR) -> bool:
    """Runs npm install (first time only) and npm run build. Returns False if it could not build."""
    npm = shutil.which("npm")   # finds npm.cmd on Windows, npm elsewhere
    if npm is None:
        say("Node.js (npm) was not found, so the web UI cannot be built. Install Node.js from https://nodejs.org.")
        return False
    try:
        if not (ui_dir / "node_modules").exists():
            say("Installing the web UI's packages (first run only)...")
            subprocess.run([npm, "ci"], cwd=ui_dir, check=True)
        say("Building the web UI...")
        subprocess.run([npm, "run", "build"], cwd=ui_dir, check=True)
        return True
    except subprocess.CalledProcessError:
        say("The web UI build failed: see the npm output above.")
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the web UI if needed, then start the API and UI.")
    parser.add_argument("--host", default="127.0.0.1", help="address to listen on (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="port to listen on (default 8000)")
    parser.add_argument("--no-build", action="store_true", help="skip the UI build check")
    parser.add_argument("--open", action="store_true", help="open the app in the browser once it starts")
    args = parser.parse_args()

    if not args.no_build and ui_is_stale() and not build_ui():
        if (UI_DIR / "dist" / "index.html").exists():
            say("Serving the last successful build of the web UI instead.")
        else:
            say("Starting the API without the web UI.")

    # 0.0.0.0 means "listen on every network address" (Docker needs this); a browser can't open it.
    shown_host = "127.0.0.1" if args.host == "0.0.0.0" else args.host
    url = f"http://{shown_host}:{args.port}"
    say(f"Open {url} for the app, or {url}/docs for the API.")
    if args.open:
        threading.Timer(1.5, webbrowser.open, args=[url]).start()   # give the server a moment to start
    uvicorn.run("src.api.main:app", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
