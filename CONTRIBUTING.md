# Contributing

Setup, tests and the nox matrix are in the README's [Development](README.md#development) section.

## Pull requests

Open a pull request as a draft and mark it ready for review when it is finished: the checks start then.

- `uvx nox` passes: lint (ruff, zizmor), the Django x Python matrix and the browser tests.
- A behaviour change states its rule in `docs/DESIGN.md` and its enforcing test in `docs/DECISIONS.md`.
- A user-visible change has a `CHANGELOG.md` entry.

## Style

- Line length 120, `ruff format`.
- Docstrings on every function, method and class, at most 2 to 3 sentences.
- Comments at most 2 lines.
