# Spotify sync (`taste.sync.spotify`)

Optional, and off until the user connects Spotify. It reads recently played tracks, and nothing else in the account. Plays become signals with `domain: "music"` and `source: "play"`.

## What it needs

| Setting | From |
|---|---|
| `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` | The user's app in the Spotify Developer Dashboard |
| Refresh token | `SPOTIFY_REFRESH_TOKEN`, or the file that `scripts/spotify_auth_helper.py` saved |

See `references/api_auth.md` for how to connect and disconnect.

## Steps

1. Run `python3 scripts/spotify_history_puller.py`. It prints `{id, name, artist, album, played_at, duration_ms}` for each play. If it names a missing setting, stop and report that.
2. Skip plays whose key `{track_id}:{played_at[:10]}` is already in `signals.jsonl`.
3. Add a signal for each new play (`domain: "music"`, `source: "play"`, `strength: 0.60`) and an item for each new track (`name`, `metadata: {artist, album, spotify_id}`).
4. Write `music/spotify_sync_checkpoint.json` with `last_sync`, `last_sync_status` and the number of plays.
5. Write the journal.

## Scheduled runs

- Schedule it only when the user asked for it.
- When sign-in fails, the script exits with an error that names what is missing. Record `last_sync_status: "failed"`, `failure_reason` and `action_required`, and don't retry.
- On a rate limit (429), wait and retry once. If it fails again, record it and stop.
- With no new plays, update `last_sync` and record 0.
