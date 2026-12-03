Build "NoteReaper", a Flask web app for exam prep. Single small codebase, no frameworks beyond Flask.

Features:
1. Paste box for past-year exam questions (one question per line or numbered list). "Reap" button -> generates flashcards (front=back Q/A pairs) + a short multiple-choice drill quiz from them.
2. Flashcard generation: primary route calls OpenRouter chat completions (POST https://openrouter.ai/api/v1/chat/completions) with model from env NOTEREAPER_MODEL (default "deepseek/deepseek-chat-v3.1:free") and key from env OPENROUTER_API_KEY. Ask for strict JSON: {"cards":[{"front":"","back":""}],"quiz":[{"q":"","options":["","","",""],"answer":0}]}. Robust JSON parse with one retry. If no key, API error, or parse failure: fall back to a deterministic local generator (sentence split, cloze-style front with a keyword blanked, back = the sentence; quiz distractors sampled from other sentences). The app must NEVER break because of the API.
3. SQLite (deckstore.py): decks table (id, title, created_at, source_text, json blob). Save every generated deck; list decks on home; deck page shows flashcards (flip on click) and drill mode (one question at a time, shows right/wrong + explanation of the correct answer, final score).
4. Export: deck -> Anki-compatible CSV (front,back) download.
5. UI: dark theme, clean and spooky (deep charcoal background, purple/violet accents, subtle gothic headings font via system fallback, no external CDNs required for core function). Responsive. Templates in templates/, css in static/.
6. No secrets, no personal data anywhere in the code. Env vars only for the key/model. README.md with setup + run instructions.
7. app.py exposes `application` for WSGI mounting under a URL prefix (respect SCRIPT_NAME via ProxyFix-style handling or PrefixMiddleware); also runs standalone on :5000 for local dev.
8. Keep dependencies to flask only. Write a tiny smoke test (tests_smoke.py) hitting the local generator path.

Do not run the Flask server interactively. When done, print the file tree.
