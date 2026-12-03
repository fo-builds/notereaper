"""NoteReaper — Flask exam-prep app.

Exposes `application` for WSGI mounting under a URL prefix.
Runs standalone on :5000 when invoked directly.
"""

import csv
import io
import os

from flask import (
    Flask,
    abort,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)

import deckstore
import generator

# ---------------------------------------------------------------------------
# App factory / WSGI setup
# ---------------------------------------------------------------------------

app = Flask(__name__)
app.secret_key = os.environ.get("NOTEREAPER_SECRET", "notereaper-dev-secret")

# Respect SCRIPT_NAME set by a reverse proxy so url_for() builds correct URLs.
# When running behind a proxy that sets X-Forwarded-Prefix, copy it to
# SCRIPT_NAME before the request is handled.
class _PrefixMiddleware:
    """Honour X-Forwarded-Prefix / SCRIPT_NAME for sub-path mounting."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        prefix = environ.get("HTTP_X_FORWARDED_PREFIX", "").rstrip("/")
        if prefix:
            environ["SCRIPT_NAME"] = prefix
            path = environ.get("PATH_INFO", "")
            if path.startswith(prefix):
                environ["PATH_INFO"] = path[len(prefix):] or "/"
        return self.wsgi_app(environ, start_response)


application = _PrefixMiddleware(app)   # WSGI entry point


# Initialise DB lazily on first request so the env var NOTEREAPER_DB is
# already in place (important for test isolation with :memory:).
# init_db() is idempotent (CREATE TABLE IF NOT EXISTS), so calling it on
# every request is safe and cheap.
@app.before_request
def _ensure_db():
    deckstore.init_db()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/", methods=["GET"])
def index():
    decks = deckstore.list_decks()
    return render_template("index.html", decks=decks)


@app.route("/reap", methods=["POST"])
def reap():
    source_text = request.form.get("source_text", "").strip()
    if not source_text:
        return redirect(url_for("index"))

    title = request.form.get("title", "").strip() or _auto_title(source_text)
    payload = generator.generate(source_text)
    deck_id = deckstore.save_deck(title, source_text, payload)
    return redirect(url_for("deck", deck_id=deck_id))


@app.route("/deck/<int:deck_id>")
def deck(deck_id: int):
    d = deckstore.get_deck(deck_id)
    if d is None:
        abort(404)
    return render_template("deck.html", deck=d)


@app.route("/deck/<int:deck_id>/export")
def export_csv(deck_id: int):
    d = deckstore.get_deck(deck_id)
    if d is None:
        abort(404)

    buf = io.StringIO()
    writer = csv.writer(buf)
    for card in d["payload"].get("cards", []):
        writer.writerow([card.get("front", ""), card.get("back", "")])

    output = make_response(buf.getvalue())
    output.headers["Content-Disposition"] = (
        f'attachment; filename="deck-{deck_id}.csv"'
    )
    output.headers["Content-Type"] = "text/csv"
    return output


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _auto_title(text: str) -> str:
    first_line = text.splitlines()[0].strip()
    return first_line[:60] + ("…" if len(first_line) > 60 else "")


# ---------------------------------------------------------------------------
# Dev entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
