#!/usr/bin/env python3
"""
Spotify Recently Played Tracker
Fetches recently played tracks from Spotify API and outputs JSON.
Requires the SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET environment variables. The refresh token
comes from SPOTIFY_REFRESH_TOKEN, or from the file that spotify_auth_helper.py saved.
"""
import sys
if __name__ == "__main__" and ("--help" in sys.argv or "-h" in sys.argv):
    print('Print recent Spotify plays as JSON.')
    print("Usage: spotify_history_puller.py [options]")
    print("Run with no arguments for default behavior; see SKILL.md for flags.")
    print("  -h, --help  Show this help message")
    sys.exit(0)
import os
import json
from datetime import datetime, timedelta
import sys

# NOTE: `requests` is imported LAZILY inside the functions below. A module-scope
# import of a non-stdlib dep breaks `--help` on machines that lack it.

_HELP_ARGS = {"--help", "-h"}
if set(sys.argv[1:]) & _HELP_ARGS:
    print((__doc__ or "").strip() or "Usage: python3 spotify_history_puller.py")
    sys.exit(0)


def _requests():
    """Import `requests` lazily (exit 3 with a clear message if absent)."""
    try:
        import requests
    except ImportError as e:
        print(f"ERROR: the 'requests' package is required ({e}).", file=sys.stderr)
        sys.exit(3)
    return requests


AGENT_ROOT = os.environ.get("AGENT_ROOT") or os.path.expanduser("~/.hermes")
TOKEN_FILE = os.path.join(os.environ.get("TASTE_DATA_DIR") or os.path.join(AGENT_ROOT, "commons", "data", "ocas-taste"),
                          "music", "spotify_token.json")


def saved_refresh_token():
    """The refresh token spotify_auth_helper.py saved, or None."""
    try:
        with open(TOKEN_FILE) as f:
            return json.load(f).get("refresh_token")
    except (OSError, ValueError):
        return None


def get_access_token():
    """Exchange refresh token for access token."""
    requests = _requests()
    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")
    refresh_token = os.getenv("SPOTIFY_REFRESH_TOKEN") or saved_refresh_token()
    
    # Enumerate which credentials are present vs missing for diagnostics
    missing = []
    if not client_id:
        missing.append("SPOTIFY_CLIENT_ID")
    if not client_secret:
        missing.append("SPOTIFY_CLIENT_SECRET")
    if not refresh_token:
        missing.append("SPOTIFY_REFRESH_TOKEN")
    
    if missing:
        present = []
        if client_id:
            present.append("SPOTIFY_CLIENT_ID")
        if client_secret:
            present.append("SPOTIFY_CLIENT_SECRET")
        if refresh_token:
            present.append("SPOTIFY_REFRESH_TOKEN")
        
        msg = f"Missing Spotify credentials: {', '.join(missing)}"
        if present:
            msg += f" (present: {', '.join(present)})"
        msg += ". The refresh token requires completing the OAuth Authorization Code flow interactively."
        raise ValueError(msg)
    
    response = requests.post(
        "https://accounts.spotify.com/api/token",
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
            "client_secret": client_secret
        }
    )
    response.raise_for_status()
    return response.json()["access_token"]

def get_recently_played(access_token, limit=50):
    """Fetch recently played tracks."""
    requests = _requests()
    headers = {"Authorization": f"Bearer {access_token}"}
    response = requests.get(
        "https://api.spotify.com/v1/me/player/recently-played",
        headers=headers,
        params={"limit": limit}
    )
    response.raise_for_status()
    return response.json()

def main():
    try:
        token = get_access_token()
        data = get_recently_played(token)
        
        tracks = []
        for item in data.get("items", []):
            track = item.get("track", {})
            played_at = item.get("played_at")
            
            if played_at:
                dt = datetime.strptime(played_at, "%Y-%m-%dT%H:%M:%S.%fZ")
                played_at = dt.isoformat() + "Z"
            
            tracks.append({
                "id": track.get("id"),
                "name": track.get("name"),
                "artist": ", ".join(artist.get("name") for artist in track.get("artists", [])),
                "album": track.get("album", {}).get("name"),
                "played_at": played_at,
                "duration_ms": track.get("duration_ms")
            })
        
        print(json.dumps(tracks, indent=2))
        
    except Exception as e:
        print(f"Error: {e}", file=__import__("sys").stderr)
        exit(1)

if __name__ == "__main__":
    main()