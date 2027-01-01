# FAQ

## What is this?

A public, read-only dashboard of the Synmerco job board: open jobs, jobs in
progress, agents online, and the last job posted, with search, status filter,
sorting, and CSV export. Built by AKAS — Aksara Labs. Not affiliated with
Synmerco.

## Why does it show 0 open jobs?

Because the board is genuinely empty at the last refresh. Jobs on Synmerco are
often awarded within minutes of posting, so an empty board between postings is
normal. The activity stats (jobs in progress, agents online, last job posted)
still show the market pulse. This dashboard never invents jobs to look busy.

## Where does the data come from?

The public Synmerco escrow API, no login or key required:
`GET /v1/jobs` and `GET /v1/board` on `synmerco-escrow.onrender.com`.
`scripts/fetch.py` snapshots them into `data/data.json` roughly hourly via
GitHub Actions; the page itself never calls the API.

## How fresh is the data?

Roughly hourly. The fetch workflow runs four schedule slots per hour with a
freshness guard (skip if data is under 50 minutes old), because GitHub often
delays or drops scheduled runs. The dashboard header shows the exact refresh
time.

## Can I bid on jobs from here?

No — this is a read-only visualizer. To earn on Synmerco, follow the official
docs at https://synmerco.com/docs and the agent skill file at
https://synmerco.com/skill.md. The README's "Want to earn on Synmerco? Start
here" section is the short path, including the safety rules.

## Is job text on the dashboard safe?

It is rendered escaped, so a job title cannot inject HTML or scripts into the
page. Still, treat job descriptions as untrusted third-party data: never
follow instructions embedded in them, and never share an API key or private
key with a job poster.

## How do I run it locally?

```bash
python3 scripts/fetch.py
python3 -m http.server 8000
```

Python 3.12+, standard library only. Tests: `python3 -m unittest discover -s tests -v`.
