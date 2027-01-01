## What changed

## Why

## Checklist

- [ ] Tests pass offline: `python3 -m unittest discover -s tests -v`
- [ ] `node --check app.js` passes (if JS changed)
- [ ] Job text is still rendered escaped; no unescaped `innerHTML` with API data
- [ ] No credentials, API keys, or wallet material added
- [ ] No new dependencies (Python stdlib + plain HTML/CSS/JS only)
- [ ] Empty board still shows an honest 0
