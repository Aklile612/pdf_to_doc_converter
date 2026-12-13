# Releasing

Releases go to [PyPI](https://pypi.org/project/pdf2doc/) through
`.github/workflows/release.yml`. The workflow builds the package, checks its
metadata, installs the wheel on Linux, macOS, and Windows (Python 3.10 and
3.14), and only then publishes it. It authenticates with PyPI's
[trusted publishing](https://docs.pypi.org/trusted-publishers/), so no API
token is stored in the repository.

## One-time setup

1. **PyPI**: sign in at <https://pypi.org>, open *Your account → Publishing →
   Add a new pending publisher*, and enter:
   - PyPI project name: `pdf2doc`
   - Owner: `HenokAsaye`
   - Repository name: `pdf_to_doc_converter`
   - Workflow name: `release.yml`
   - Environment name: `pypi`
2. **TestPyPI** (for dry runs): do the same at <https://test.pypi.org> with
   environment name `testpypi`.
3. **GitHub**: in the repository's *Settings → Environments*, create `pypi`
   and `testpypi`. For `pypi`, add yourself under *Required reviewers*, so
   every upload to PyPI waits for your approval.

## Making a release

1. Update `__version__` in `pdf2doc/__init__.py`, for example to `0.2.0`.
2. In `CHANGELOG.md`, move the entries under *Unreleased* into a new section
   for the version, with today's date, and update the links at the bottom.
3. Open a pull request with these two changes and merge it once CI passes.
4. Optional dry run: in *Actions → Release*, choose *Run workflow* on `main`.
   It publishes to TestPyPI; check the result with
   `pip install -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ pdf2doc`.
5. On GitHub, *Releases → Draft a new release*: create the tag `v0.2.0` on
   `main` (it must match `__version__`, or the workflow stops), paste the
   changelog section as the description, and publish it.
6. Approve the `pypi` deployment when the workflow asks. A minute later,
   `pip install pdf2doc==0.2.0` works.

A version number can be uploaded to PyPI only once. If a release is broken,
fix it and release the next patch version, for example `0.2.1`.
