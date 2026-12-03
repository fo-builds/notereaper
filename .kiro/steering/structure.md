# Structure

- app.py: Flask routes (/, /reap POST, /deck/<id>, /deck/<id>/export), WSGI entry.
- generator.py: LLM generation + local fallback generator.
- deckstore.py: SQLite deck store.
- templates/, static/: dark-theme UI, no external CDNs required for core function.
- tests_smoke.py: smoke tests.
- SPEC.md: original build specification.
