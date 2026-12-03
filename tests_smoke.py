"""Smoke tests for NoteReaper — exercises the local generator path only.

Run with:  python tests_smoke.py
No network, no API key required.
"""

import json
import sys
import os

# Ensure local generator is used (no key)
os.environ.pop("OPENROUTER_API_KEY", None)
# Use in-memory SQLite for test isolation
os.environ["NOTEREAPER_DB"] = ":memory:"

import generator
import deckstore
from app import app

# Prime the in-memory DB
deckstore.init_db()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def assert_equal(a, b, msg=""):
    if a != b:
        raise AssertionError(f"{msg}: expected {b!r}, got {a!r}")

def assert_true(val, msg=""):
    if not val:
        raise AssertionError(msg or f"Expected truthy, got {val!r}")

def assert_in(val, container, msg=""):
    if val not in container:
        raise AssertionError(msg or f"{val!r} not in {container!r}")

PASS = "\033[32mPASS\033[0m"
FAIL = "\033[31mFAIL\033[0m"


def run(name, fn):
    try:
        fn()
        print(f"  {PASS}  {name}")
        return True
    except Exception as exc:
        print(f"  {FAIL}  {name}")
        print(f"         {exc}")
        return False


# ---------------------------------------------------------------------------
# Generator tests
# ---------------------------------------------------------------------------

SAMPLE = """\
1. What is the powerhouse of the cell?
2. Describe the process of photosynthesis.
3. What is Newton's second law of motion?
4. Define osmosis in biological membranes.
"""


def test_local_generate_returns_valid_schema():
    result = generator.generate(SAMPLE)
    assert_true(isinstance(result, dict), "result must be dict")
    assert_true(isinstance(result.get("cards"), list), "cards must be list")
    assert_true(isinstance(result.get("quiz"), list), "quiz must be list")
    assert_true(len(result["cards"]) > 0, "at least one card")
    assert_true(len(result["quiz"]) > 0, "at least one quiz item")


def test_card_shape():
    result = generator.generate(SAMPLE)
    for card in result["cards"]:
        assert_in("front", card, "card has front")
        assert_in("back", card, "card has back")
        assert_true(card["front"], "front not empty")
        assert_true(card["back"], "back not empty")


def test_quiz_shape():
    result = generator.generate(SAMPLE)
    for item in result["quiz"]:
        assert_in("q", item)
        assert_true(isinstance(item["options"], list))
        assert_equal(len(item["options"]), 4, "four options")
        assert_true(0 <= item["answer"] <= 3, "answer index in range")


def test_deterministic():
    r1 = generator.generate(SAMPLE)
    r2 = generator.generate(SAMPLE)
    assert_equal(
        json.dumps(r1, sort_keys=True),
        json.dumps(r2, sort_keys=True),
        "local generator is deterministic",
    )


def test_single_question():
    result = generator.generate("What is mitosis?")
    assert_true(len(result["cards"]) >= 1)
    assert_true(len(result["quiz"]) >= 1)


def test_empty_input_no_crash():
    # Should not raise; falls back gracefully
    result = generator.generate("   ")
    assert_true(isinstance(result, dict))


# ---------------------------------------------------------------------------
# DB / deckstore tests
# ---------------------------------------------------------------------------

def test_save_and_retrieve():
    deckstore.init_db()
    payload = generator.generate(SAMPLE)
    deck_id = deckstore.save_deck("Test Deck", SAMPLE, payload)
    assert_true(isinstance(deck_id, int) and deck_id > 0, "valid id returned")
    d = deckstore.get_deck(deck_id)
    assert_equal(d["title"], "Test Deck")
    assert_equal(d["payload"]["cards"], payload["cards"])


def test_list_decks():
    deckstore.init_db()
    decks = deckstore.list_decks()
    assert_true(isinstance(decks, list))
    if decks:
        assert_in("id", decks[0])
        assert_in("title", decks[0])


def test_missing_deck_returns_none():
    deckstore.init_db()
    result = deckstore.get_deck(999999)
    assert_equal(result, None)


# ---------------------------------------------------------------------------
# Flask / HTTP tests
# ---------------------------------------------------------------------------

def test_home_200():
    with app.test_client() as client:
        resp = client.get("/")
        assert_equal(resp.status_code, 200, "GET / returns 200")


def test_reap_post_redirects():
    with app.test_client() as client:
        resp = client.post(
            "/reap",
            data={"source_text": SAMPLE, "title": "Smoke Test Deck"},
            follow_redirects=False,
        )
        assert_equal(resp.status_code, 302, "POST /reap redirects")


def test_reap_post_creates_deck():
    with app.test_client() as client:
        resp = client.post(
            "/reap",
            data={"source_text": SAMPLE, "title": "HTTP Test Deck"},
            follow_redirects=True,
        )
        assert_equal(resp.status_code, 200)
        body = resp.data.decode()
        assert_in("HTTP Test Deck", body)


def test_deck_page_contains_flashcards():
    with app.test_client() as client:
        client.post("/reap", data={"source_text": SAMPLE, "title": "FC Test"})
        resp = client.get("/deck/1")
        # deck/1 may not exist if previous tests used a fresh db; use last deck
        decks = deckstore.list_decks()
        if decks:
            resp = client.get(f"/deck/{decks[0]['id']}")
            assert_equal(resp.status_code, 200)
            body = resp.data.decode()
            assert_in("flashcard", body)


def test_export_csv():
    with app.test_client() as client:
        client.post("/reap", data={"source_text": SAMPLE, "title": "Export Test"})
        decks = deckstore.list_decks()
        if decks:
            resp = client.get(f"/deck/{decks[0]['id']}/export")
            assert_equal(resp.status_code, 200)
            assert_in("text/csv", resp.content_type)


def test_404_on_missing_deck():
    with app.test_client() as client:
        resp = client.get("/deck/9999999")
        assert_equal(resp.status_code, 404)


def test_reap_empty_redirects_home():
    with app.test_client() as client:
        resp = client.post("/reap", data={"source_text": ""}, follow_redirects=False)
        assert_equal(resp.status_code, 302)


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

TESTS = [
    ("local_generate returns valid schema", test_local_generate_returns_valid_schema),
    ("card shape", test_card_shape),
    ("quiz shape", test_quiz_shape),
    ("deterministic output", test_deterministic),
    ("single question input", test_single_question),
    ("empty input no crash", test_empty_input_no_crash),
    ("save and retrieve deck", test_save_and_retrieve),
    ("list decks", test_list_decks),
    ("missing deck returns None", test_missing_deck_returns_none),
    ("GET / returns 200", test_home_200),
    ("POST /reap redirects", test_reap_post_redirects),
    ("POST /reap creates deck", test_reap_post_creates_deck),
    ("deck page contains flashcards", test_deck_page_contains_flashcards),
    ("export CSV", test_export_csv),
    ("404 on missing deck", test_404_on_missing_deck),
    ("empty reap redirects home", test_reap_empty_redirects_home),
]


if __name__ == "__main__":
    print("\nNoteReaper smoke tests\n")
    results = [run(name, fn) for name, fn in TESTS]
    passed = sum(results)
    total = len(results)
    print(f"\n{passed}/{total} passed\n")
    sys.exit(0 if passed == total else 1)
