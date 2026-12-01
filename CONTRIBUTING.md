# Contributing

Setup, tests and the nox matrix are in the README's [Development](README.md#development) section.

## Pull requests

- `uvx nox` passes: lint (ruff, zizmor) and the Django x Python matrix.
- A user-visible change has a `CHANGELOG.md` entry.

## Style

- Line length 120, `ruff format`.
- Docstrings on every function, method and class, at most 2 to 3 sentences.
- Comments at most 2 lines.
