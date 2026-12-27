# When Google sign-in fails in a scheduled run

Report it and carry on with what still works. Don't try to repair or replace a sign-in: that is the user's to do.

## What to report

1. Which account and which file failed, and the error.
2. That the user needs to sign in again, with which account, and that `gmail.readonly` and `calendar.readonly` are enough.
3. What still ran. The Styx delta uses its own key and works without Google sign-in.
4. The state of the model: number of signals and items, share enriched, and the date of the newest signal.

Record `degraded: gmail` or `degraded: calendar` in the evidence log.

## Tell the causes apart

| What you see | Cause | What helps |
|---|---|---|
| `invalid_grant` | Access was withdrawn or has lapsed | The user signs in again. No retry helps |
| `Expecting value: line 1 column 1`, or a file of 0 bytes | The token file is empty | The user signs in again |
| Success, 0 messages, and `Initialized ... with agent_email.json` | The user's token was skipped and the agent's account was used | Find out why the first file was skipped. The reason is on the line above |
| MCP tools can't be reached, but `taste_scan.py` works | The MCP server is down, the sign-in is fine | Report the server. Taste's scripts don't need it |
| 403 `insufficientPermissions` on calendar only | The token has no calendar scope | The user signs in again with both scopes |

Two of these can happen at once. Report each.

Don't retry MCP tools in a loop. The waiting time uses up the run.

## Check the files without opening them

```bash
wc -c "${GOOGLE_CREDS_DIR:-$HOME/.google_workspace_mcp/credentials}"/*.json
```

A file of 0 bytes is empty. Never print a token file's contents.
