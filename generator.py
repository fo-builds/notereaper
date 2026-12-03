"""Flashcard + quiz generation for NoteReaper.

Primary path: OpenRouter API (model from NOTEREAPER_MODEL env var).
Fallback path: deterministic local generator — always works.
"""

import json
import logging
import os
import random
import re
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
_DEFAULT_MODEL = "deepseek/deepseek-chat-v3.1:free"

_SCHEMA_PROMPT = (
    "You are a study assistant. Given these exam questions, produce ONLY valid JSON "
    "matching this schema exactly, with no extra text:\n"
    '{"cards":[{"front":"<question>","back":"<answer>"}],'
    '"quiz":[{"q":"<question>","options":["","","",""],"answer":<0-3 index>}]}\n\n'
    "Make each card front a question and back a concise answer. "
    "Make 4-option multiple-choice quiz items, one per card (up to 10). "
    "Output nothing outside the JSON object."
)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate(source_text: str) -> dict:
    """Return {'cards': [...], 'quiz': [...]} from source_text.

    Tries the OpenRouter API first; falls back to the local generator on any
    error or parse failure.
    """
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if api_key:
        result = _try_api(source_text, api_key, retries=1)
        if result is not None:
            return result
        logger.warning("API generation failed; using local fallback.")
    else:
        logger.info("No OPENROUTER_API_KEY set; using local generator.")

    return _local_generate(source_text)


# ---------------------------------------------------------------------------
# OpenRouter path
# ---------------------------------------------------------------------------

def _try_api(source_text: str, api_key: str, retries: int = 1) -> dict | None:
    model = os.environ.get("NOTEREAPER_MODEL", _DEFAULT_MODEL)
    messages = [
        {"role": "system", "content": _SCHEMA_PROMPT},
        {"role": "user", "content": source_text.strip()},
    ]
    body = json.dumps({"model": model, "messages": messages}).encode()
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "HTTP-Referer": "https://notereaper.local",
        "X-Title": "NoteReaper",
    }
    req = urllib.request.Request(_OPENROUTER_URL, data=body, headers=headers, method="POST")

    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode()
        except urllib.error.HTTPError as exc:
            logger.warning("OpenRouter HTTP %s on attempt %d", exc.code, attempt)
            continue
        except Exception as exc:  # noqa: BLE001
            logger.warning("OpenRouter request error on attempt %d: %s", attempt, exc)
            continue

        payload = _parse_api_response(raw)
        if payload is not None:
            return payload
        logger.warning("JSON parse failed on attempt %d; retrying.", attempt)

    return None


def _parse_api_response(raw: str) -> dict | None:
    try:
        envelope = json.loads(raw)
        content = envelope["choices"][0]["message"]["content"]
    except (KeyError, IndexError, json.JSONDecodeError) as exc:
        logger.warning("Unexpected API envelope: %s", exc)
        return None
    return _parse_payload(content)


def _parse_payload(text: str) -> dict | None:
    """Extract and validate the JSON payload from model output."""
    # Strip markdown code fences if present
    text = re.sub(r"```(?:json)?", "", text).strip()
    # Try to find the outermost {...}
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group())
    except json.JSONDecodeError:
        return None

    if not _validate(data):
        return None
    return data


def _validate(data: dict) -> bool:
    if not isinstance(data, dict):
        return False
    cards = data.get("cards")
    quiz = data.get("quiz")
    if not isinstance(cards, list) or not isinstance(quiz, list):
        return False
    for c in cards:
        if not (isinstance(c, dict) and "front" in c and "back" in c):
            return False
    for q in quiz:
        if not (
            isinstance(q, dict)
            and "q" in q
            and isinstance(q.get("options"), list)
            and len(q["options"]) == 4
            and isinstance(q.get("answer"), int)
        ):
            return False
    return True


# ---------------------------------------------------------------------------
# Local fallback generator
# ---------------------------------------------------------------------------

def _local_generate(source_text: str) -> dict:
    sentences = _extract_sentences(source_text)
    if not sentences:
        sentences = ["No questions provided."]

    cards = [_make_card(s) for s in sentences]
    quiz = [_make_quiz_item(i, sentences) for i in range(min(len(sentences), 10))]
    return {"cards": cards, "quiz": quiz}


def _extract_sentences(text: str) -> list[str]:
    """Split text into individual question/sentence tokens."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    cleaned = []
    for line in lines:
        # Strip leading numbering like "1." "1)" "Q1."
        line = re.sub(r"^[\d]+[\.\)]\s*", "", line)
        line = re.sub(r"^[Qq][\d]*[\.\):]?\s*", "", line)
        if line:
            cleaned.append(line)
    return cleaned


def _keyword(sentence: str) -> str:
    """Pick the most significant word in the sentence to blank out."""
    # Ignore short stop words; prefer nouns/long words
    stop = {
        "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
        "have", "has", "had", "do", "does", "did", "will", "would", "could",
        "should", "may", "might", "shall", "can", "to", "of", "in", "on",
        "at", "by", "for", "with", "about", "and", "or", "not", "this",
        "that", "it", "its", "their", "they", "we", "you", "i", "what",
        "when", "where", "which", "who", "how", "why",
    }
    words = re.findall(r"\b[A-Za-z]{4,}\b", sentence)
    candidates = [w for w in words if w.lower() not in stop]
    if not candidates:
        candidates = words if words else [sentence.split()[0]]
    # Prefer longer words as they tend to be more content-bearing
    candidates.sort(key=len, reverse=True)
    return candidates[0]


def _make_card(sentence: str) -> dict:
    kw = _keyword(sentence)
    front = re.sub(r"\b" + re.escape(kw) + r"\b", "_____", sentence, count=1)
    if front == sentence:
        front = sentence  # fallback: show as-is
    return {"front": front, "back": sentence}


def _make_quiz_item(index: int, sentences: list[str]) -> dict:
    correct_sentence = sentences[index]
    kw = _keyword(correct_sentence)

    # Gather distractors from other sentences
    other_keywords = [
        _keyword(s) for i, s in enumerate(sentences) if i != index
    ]
    # Deduplicate and limit
    seen = {kw}
    distractors = []
    for w in other_keywords:
        if w not in seen:
            seen.add(w)
            distractors.append(w)
        if len(distractors) == 3:
            break

    # Pad if not enough unique distractors
    fallbacks = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta"]
    for fb in fallbacks:
        if len(distractors) == 3:
            break
        if fb not in seen:
            distractors.append(fb)
            seen.add(fb)

    # Build options with correct answer at a stable position
    rng = random.Random(index)  # deterministic per item
    answer_pos = rng.randint(0, 3)
    options = distractors[:3]
    options.insert(answer_pos, kw)

    question = re.sub(r"\b" + re.escape(kw) + r"\b", "_____", correct_sentence, count=1)

    return {
        "q": question,
        "options": options,
        "answer": answer_pos,
        "explanation": correct_sentence,
    }
