# API authentication

What Taste needs to sign in to Gmail, Google Calendar and Spotify.

## Google

### Access

Taste only reads. Two scopes are enough:

- `https://www.googleapis.com/auth/gmail.readonly`
- `https://www.googleapis.com/auth/calendar.readonly`

Don't grant `gmail.modify` or full `calendar` for Taste. If a token was granted more, `taste_scan.py` says so in its output.

### Token files

`taste_scan.py` looks in `$GOOGLE_CREDS_DIR` (default `~/.google_workspace_mcp/credentials`) for two files:

| File | Account |
|---|---|
| `operator_email.json` | The user. Used for email and calendar |
| `agent_email.json` | The agent's own account. Used only when the user's can't be |

It reads these files and never writes to them. When an access token has expired it gets a new one and keeps it in memory.

The agent's account has no order emails. Always check that the output says `Initialized Gmail and Calendar with operator_email.json`.

`email_scan.py` uses the agent's shared helper, `$AGENT_ROOT/scripts/google_auth.py`, with the same two scopes and the account in `OCAS_OPERATOR_EMAIL`.

### When access was withdrawn

`invalid_grant` means that the token no longer works. The user has to sign in again with whatever tool made the token. Tell them which account and which two scopes, and stop. See `references/cron_failure.md`.

### Calendar scope missing

If calendar calls fail with a 403 or `insufficientPermissions` while Gmail works, the token has no calendar scope. The user signs in again with both scopes.

## Spotify (optional)

Taste reads recently played tracks, and only after the user has connected Spotify. The scope is `user-read-recently-played`.

1. The user makes an app at https://developer.spotify.com/dashboard and sets `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET`. The app's redirect URI must match `SPOTIFY_REDIRECT_URI` (default `http://localhost:8888/callback`).
2. The user runs `python3 scripts/spotify_auth_helper.py` on a computer with a browser and signs in. Without a browser on that machine, `--manual` prints the address and reads the one they are sent back to.
3. The helper saves the token in `music/spotify_token.json` in the data folder, readable only by its owner.
4. `python3 scripts/spotify_history_puller.py` prints recent plays as JSON. It uses `SPOTIFY_REFRESH_TOKEN` if set, and the saved file otherwise.

An app sign-in without a user (client credentials) can't read listening history.

To disconnect, delete `music/spotify_token.json` and remove the app under Apps in the Spotify account.
