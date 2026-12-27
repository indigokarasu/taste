# Automation

Nothing here is scheduled by installing the skill. Offer a job, say what it reads and how often it runs, and create it only when the user says yes. They can stop any job in the agent's scheduler.

| Job | Suggested time | What it does |
|---|---|---|
| `taste:scan` | Daily, midday | Email scan, then the Styx delta, then the integrity check |
| `taste:historical-calendar` | Daily or weekly | Calendar scan for restaurants and hotels |
| `taste:sync-spotify` | Daily | Recent plays. Only if the user connected Spotify |
| `taste:menu-monitor` | Weekly | Looks at the menu pages the user listed and reports new dishes |

The Styx delta needs Styx to have run first, so schedule it after Styx's own sync.

A scheduled run uses only the scripts that ship with this skill. A refused approval is a stop: write nothing, record `degraded: approval_required` and tell the user.
