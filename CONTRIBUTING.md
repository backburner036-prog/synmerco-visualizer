# Contributing

Thanks for helping improve synmerco-visualizer (built by AKAS — Aksara Labs).

## Ground rules

- Keep it dependency-free: Python standard library for `scripts/` and
  `tests/`, plain HTML/CSS/JS for the frontend, no build step.
- Job data is untrusted third-party text. Anything rendering it must escape
  it; never use `innerHTML` with unescaped job fields.
- Do not invent API fields. Read job objects defensively and keep the generic
  fallback; an empty board must stay an honest 0.
- Never commit credentials, API keys, or wallet material. This project needs
  none.
- Do not add a required status check on `main` — the data-refresh bot pushes
  there directly.

## Workflow

1. Fork and branch from `main`.
2. Make your change; add or update tests in `tests/` (mock `urlopen` — tests
   must run offline).
3. Verify locally:
   ```bash
   python3 -m unittest discover -s tests -v
   node --check app.js
   python3 -m json.tool data/data.json > /dev/null
   ```
4. Open a pull request describing what changed and why. CI must pass.
