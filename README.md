# NoteReaper 💀

Exam prep powered by your own past-year questions. Paste questions, hit **Reap**, get flashcards and a multiple-choice drill quiz — saved in a local SQLite database.

---

## Requirements

- Python 3.11+
- Flask (only external dependency)

## Setup

```bash
cd notereaper
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install flask
```

## Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY` | _(unset)_ | Your [OpenRouter](https://openrouter.ai) API key. If absent, the built-in local generator is used. |
| `NOTEREAPER_MODEL` | `deepseek/deepseek-chat-v3.1:free` | OpenRouter model identifier. |
| `NOTEREAPER_SECRET` | `notereaper-dev-secret` | Flask session secret key. Change for production. |
| `NOTEREAPER_DB` | `notereaper.db` | SQLite database file path. |

Export them before running:

```bash
export OPENROUTER_API_KEY=sk-or-...
export NOTEREAPER_MODEL=deepseek/deepseek-chat-v3.1:free   # optional
```

## Run (development)

```bash
python app.py
```

Open <http://localhost:5000>.

## Run (production / WSGI)

The `application` object in `app.py` is a WSGI-compatible entry point and honours `X-Forwarded-Prefix` for sub-path mounting.

Example with **gunicorn**:

```bash
pip install gunicorn
gunicorn 'app:application' --bind 0.0.0.0:8000
```

Reverse-proxy example (nginx, mounted at `/notereaper`):

```nginx
location /notereaper/ {
    proxy_pass http://127.0.0.1:8000/;
    proxy_set_header X-Forwarded-Prefix /notereaper;
}
```

## Smoke tests

```bash
python tests_smoke.py
```

No API key or network required — exercises the local generator path only.

## Features

- **Reap**: paste exam questions → AI (or local fallback) generates flashcards and a 4-option MCQ drill quiz.
- **Flashcards**: click to flip (3-D CSS animation).
- **Drill mode**: one question at a time, correct/wrong feedback with explanation, final score.
- **Anki export**: download any deck as a CSV compatible with Anki's plain-text import.
- **Dark / spooky theme**: deep charcoal + purple/violet, no external CDN dependency.
- **Never breaks**: if the API is unavailable or returns bad JSON, the local generator kicks in automatically.

## Project layout

```
notereaper/
├── app.py           # Flask routes + WSGI entry point
├── generator.py     # OpenRouter API + local fallback generator
├── deckstore.py     # SQLite persistence
├── requirements.txt
├── tests_smoke.py   # Smoke tests (local path only)
├── static/
│   └── style.css
└── templates/
    ├── base.html
    ├── index.html
    └── deck.html
```
