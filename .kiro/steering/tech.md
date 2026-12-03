# Technology

- Python 3.11+, Flask as the only external dependency.
- SQLite via deckstore.py for deck persistence.
- Flashcard generation via OpenRouter chat completions
  (model from NOTEREAPER_MODEL, key from OPENROUTER_API_KEY) with strict
  JSON parsing and one retry; falls back to a local deterministic generator
  (sentence split, cloze fronts, distractors sampled from other sentences).
- WSGI-compatible: app.py exposes `application` and honours X-Forwarded-Prefix
  for sub-path mounting.
- Smoke tests in tests_smoke.py cover the local generator path.
