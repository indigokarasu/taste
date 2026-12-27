# Spotify sync has no refresh token

**You see:** `Missing Spotify credentials: SPOTIFY_REFRESH_TOKEN`, or the job reports `DEGRADED`.

**Why:** Spotify gives listening history only to an app that the user signed in to, in a browser. A scheduled run can't do that, and retrying doesn't help.

**What the user does, once:**

1. On a computer with a browser, with `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` set:
   ```bash
   python3 scripts/spotify_auth_helper.py
   ```
   It opens Spotify's sign-in page and saves the token in `music/spotify_token.json` in the data folder, readable only by its owner.
2. Check it:
   ```bash
   python3 scripts/spotify_history_puller.py
   ```
   It prints recent plays as JSON.

If the scan runs on another machine, the user sets `SPOTIFY_REFRESH_TOKEN` there, the way they set other secrets. Never put the token in a chat, a log or a journal.

Until then leave the sync off and say so once. Spotify is optional, and everything else works without it.
