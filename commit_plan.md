# Commit plan

Each checked group corresponds to a local commit, in order.

- [x] `c7df3c6` **Raise the Python minimum to 3.11** — Update Poetry metadata and lockfile, CI, Ruff, README and changelog. Verify the wheel requires Python 3.11 or later.
- [x] `a79765e` **Use Python 3.11 features** — Replace compatibility helpers with standard library types and enums, simplify Trogon registration, postpone annotations across the package, and support both union syntaxes in XML models.
- [x] `d621b5e` **Fix register detail typing and serialization** — Support float lookup, preserve nested container types, type integer and slice access, and keep DataFrame support optional.
- [x] `54e223b` **Preserve concrete Popolo extra types** — Parameterize the mixin and validate assignments before they can break localised access. Convert membership end reasons to the enum before updating dates.
- [x] `8cd6eed` **Resolve remaining type diagnostics** — Review dynamic XML and enum behavior, narrow test values and remove obsolete ignores. Check ty and Pyright for regressions.

## Scottish scraper support

- [x] `0a3a282` Accept Scottish committee GIDs and construct vote lists from models or dictionaries.
- [x] `cc360d6` Support XML aliases and Python field names, and add mixed content constructors.
- [x] `b2d7897` Distinguish Popolo lookup failures and expose name candidates.
- [x] (included with this plan update) Calculate division counts and validate reported totals on request.

The transcript schema refresh also includes the existing Source, Question and Reply models. Keep the original discriminator spelling as a compatibility alias.

Verification on Python 3.11 covered 260 tests including README examples, with five deprecation warnings in Popolo identifier handling. Ruff, ty and Pyright passed. The 31 targeted transcript construction and Popolo feature tests also passed with Pydantic 2.7.1.

## Python migration review notes

- The register changes are in `models/interests.py` and `tests/test_interests_features.py`. The DataFrame protocol accepts objects supporting `to_dict(orient="records")` without requiring pandas.
- The Popolo changes are in `models/popolo.py`, `models/popolo_extras.py` and `tests/test_popolo_bilingual.py`.
- The final group covers dynamic class creation in XML and enum helpers, HTTP retry tests using MockTransport, and test assertions for optional and dynamic values. Three Pydantic collection models intentionally iterate over items instead of field pairs. Their iterator overrides have targeted ty and Pyright exceptions.

## Python migration verification

The Python migration passed all 243 tests including README examples on Python 3.11. Ruff passed. The initial ty review found 33 errors and 10 warnings, all present before the migration.

After the fixes, all 246 tests including README examples passed on Python 3.11 with three existing deprecation warnings. The supported CI matrix also includes Python 3.12 through 3.14.

- `uvx ty check` passed across the repository.
- `pyright --pythonversion 3.11 src` passed.
- `ruff check src tests` and `ruff format --check src` passed.
- A separate smoke test with pandas successfully serialized a DataFrame using Pydantic's strict warning mode.
