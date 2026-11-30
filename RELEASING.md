# Releasing

1. **CHANGELOG entry** for the version, citing the decision ids of `docs/DESIGN.md`.
2. **Bump `version`** in `pyproject.toml` (PEP 440; alphas look like `0.1.0a2`).
3. **PR merged to `main`** with CI green.
4. **Tag on main:** `git tag vX.Y.Z <merge-commit> && git push origin vX.Y.Z`. The tag equals the pyproject version
   (the workflow checks). The [release workflow](.github/workflows/release.yml) re-runs CI, builds the sdist and the
   wheel and publishes to PyPI with trusted publishing.

## One-time PyPI setup (maintainer)

Publishing uses [PyPI trusted publishing](https://docs.pypi.org/trusted-publishers/) (OIDC): no API token is stored.

1. On PyPI, https://pypi.org/manage/account/publishing/, *Add a new pending publisher* (GitHub tab):
   - PyPI project name: `django-admin-htmx`
   - Owner: `RamezIssac`, repository: `django-admin-htmx`
   - Workflow name: `release.yml`, environment name: `pypi`
2. On GitHub, Settings, Environments: create `pypi` (optionally with required reviewers).
3. Tag the merge commit as in step 4 above. PyPI creates the project on the first publish.
