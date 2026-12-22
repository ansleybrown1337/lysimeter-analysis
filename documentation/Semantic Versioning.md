# Versioning and release guide

The historical GitHub tag `V1.0` identifies the beta. Use `v2.0.0` for the next stable release. Leave existing tags unchanged. For subsequent releases, follow [Semantic Versioning](https://semver.org/) for the public API. Increment the major version for incompatible changes, the minor version for compatible features and the patch version for compatible fixes.

## Before a release

1. Confirm that the repository snapshot and release assets are approved for public distribution before creating a tag or enabling archival. Check inputs, plots and historical outputs as well as source files. Excluding files from the Python distributions does not remove them from a GitHub release or its archive.
2. Set the version in [the package](../code/lysimeter_analysis/__init__.py) and [CITATION.cff](../CITATION.cff). The build reads the package version automatically. Add the release date to the citation and [changelog](../CHANGELOG.md) when known. Cite a DOI only after one has been assigned. See [Zenodo's citation guidance](https://help.zenodo.org/docs/vcs/describe-software/citation-file/).
3. Update the [project description](../code/README.md) and [run guide](./How%20to%20run.md) as needed. Keep the two copies of the GPL version 2 license identical.
4. Run the checks below in a fresh environment from the repository root, with an empty `dist` folder. The commands use PowerShell.

```powershell
python -m pip install build twine PyYAML
python -m build code --outdir dist
python -m twine check --strict "dist/*"
python .github/check_release.py
$wheel = (Get-ChildItem dist/*.whl).FullName
python -m pip install "$wheel[app]"
python -m pip check
run_analysis --help
lysimeter-app --help
python -m unittest discover -s code/tests -v
```

Launch `lysimeter-app` outside the checkout and verify that it accepts uploaded files. The repository tests use the example inputs from the checkout. The distribution check verifies the archive contents, author names, version and license.

## Set up PyPI once

Create the GitHub Actions environment `pypi` and configure release protections, including a required reviewer where available. Register a [pending trusted publisher on PyPI](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) for a new project. For an existing project, configure the publisher in its settings.

| Setting | Value |
| --- | --- |
| PyPI project | `lysimeter-analysis` |
| GitHub owner | `ansleybrown1337` |
| Repository | `lysimeter-analysis` |
| Workflow filename | `python-publish.yml` |
| Environment | `pypi` |

The [workflow](../.github/workflows/python-publish.yml) uses short-lived credentials. Pull requests and manual runs perform checks only. Run it manually before the first release to verify CI.

## Publish

After all checks and approvals, publish a stable GitHub release using a lowercase `v` followed by the exact version. This triggers a build and tests. Only the publish job receives permission to request a PyPI token. Prereleases skip publication.

Verify the published wheel in a new environment using the version just released, for example `python -m pip install "lysimeter-analysis[app]==2.0.0"`. Check both commands and confirm the software citation and archive metadata.
