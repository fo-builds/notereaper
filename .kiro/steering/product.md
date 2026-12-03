# Product: NoteReaper

Exam-prep web app that turns past-year exam questions into study material.
Users paste past-year questions, hit Reap, and get flashcards plus a
multiple-choice drill quiz, saved as decks in a local SQLite database.

Core principle: the app must never break because of the AI API. Every
generation path has a deterministic local fallback.
