# Contributing

Contributions are welcome. Please open an issue before a large change so the
API and card layout can be discussed early.

## Development setup

Starrail Cards supports Python 3.11 and newer. From the repository root, create
an editable install with the test and documentation extras:

```sh
py -3.12 -m pip install -e ".[test,docs]"
```

Use the project's interpreter for all checks. The test suite uses synthetic
fixtures and runs offline:

```sh
py -3.12 -m pytest -q
py -3.12 -m ruff check src tests
py -3.12 -m mypy src/starrail_cards
py -3.12 -m mkdocs build --strict
```

`main.py` is a separate live gallery command. It reads local environment
values, may contact Enka or HoYoLAB, and is not required for the offline test
suite. Never commit credentials or generated account responses.

## Changes to cards and assets

- Keep public methods typed and add a focused fixture test for every new card
  or option.
- Add translations to every supported locale when user-facing text changes.
- Keep packaged artwork under `src/starrail_cards/assets/` and use the existing
  asset manager rather than reading files directly from a working directory.
- Generated `build/`, `dist/`, `site/` and `.starrail_cache/` directories stay
  untracked.
- Gallery images are documentation assets. Keep each image below 1 MiB and
  follow the privacy guide by masking names, UIDs and signatures while keeping
  representative stats and progress.

## Pull requests

Describe the user-visible behavior, include tests and note any provider or
layout assumptions. Keep commits focused and use a Conventional Commit style,
for example `feat: add exploration card` or `docs: clarify replay lifecycle`.
Review the generated documentation locally before requesting review.

