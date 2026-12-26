# Releasing

The package is published through the `pypi` GitHub Actions environment using
PyPI Trusted Publishing. Configure the PyPI publisher with owner `wispsy`,
repository `parse-ecma404`, workflow `release.yaml`, and environment `pypi`.
Protect release tags so the publishing job can run; the workflow also requires
the tagged commit to be on `main`.

Use the manually dispatched **Release** workflow on an explicit `vX.Y.Z` tag.
It verifies the tagged tests, builds and installs both distributions, binds a
SHA-256 receipt to the exact source commit, and checks that the version is not
already on PyPI. The `publish` input defaults to `false`; enabling it requires
a protected tag and the `pypi` environment's approval policy.

For local checks, run `python scripts/verify.py --mode all --reports <dir>`
with CPython 3.14. Reports should be written outside the checkout or under the
ignored `.pilot-reports/` directory.
