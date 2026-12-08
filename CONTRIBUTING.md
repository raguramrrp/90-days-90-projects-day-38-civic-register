# Contributing to CIVIC REGISTER

Thank you for your interest in contributing to **CIVIC REGISTER**!

## How You Can Contribute

1. **Permitted Public RSS/Atom Sources**: Suggest or add verified public syndication feeds in `app/database/seed_reference.py` only when the publisher explicitly exposes a public RSS/Atom feed without paywall circumvention. Include accurate `website`, `license_notes`, and `is_official` metadata.
2. **Tamil Localization & District Gazetteer**: Improve Tamil UI translations in `app/web/i18n.py` or add verified city/locality aliases in `app/database/tamil_nadu_data.py`.
3. **NLP & Clustering Enhancements**: Extend `app/nlp/` modules (e.g., `SemanticEmbedder` backends, Tamil stopword coverage, evaluation benchmarks) with accompanying Pytest unit tests in `tests/`.
4. **Bug Fixes & Accessibility**: Submit reproducible test cases alongside fixes.

## Contribution Rules

- Never commit `.env` files, API keys, passwords, or local `.db` files containing third-party publisher articles.
- Never add scrapers that bypass paywalls, `robots.txt`, CAPTCHAs, or authentication gates.
- Run `test.bat` (and `RUN_PLAYWRIGHT=1 pytest -v` for UI changes) before opening a pull request.
