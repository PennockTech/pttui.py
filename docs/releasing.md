# Releasing

For the maintainer.  Nobody else, and no agent, changes the version or
tags.

The version lives in `pyproject.toml` and, as uv records it, `uv.lock`.
Between releases it is the next patch as a dev release (`0.1.1.dev0`); at
a release commit it is exactly the tag.
[convco](https://github.com/convco/convco) (`cargo install --locked
convco`) computes the next version from the Conventional Commits since
the last tag.

```sh
task next-version:show                          # what the next release would be
VERSION_OVERRIDE=v0.2.0 task next-version:show  # or choose it
```

## Once, before the first release

1. On PyPI, under
   [Publishing](https://pypi.org/manage/account/publishing/), add a pending
   publisher: project `pttui`, owner `PennockTech`, repository `pttui.py`,
   workflow `release.yaml`, environment `pypi`.
2. On GitHub, create the environment `pypi`, and a ruleset that stops `v*`
   tags from being moved or deleted.

A pending publisher does not reserve the name: only the first release does.

## Before tagging

See what the lock file is behind on, and decide whether to take it now:

```sh
task outdated    # changes nothing; `uv run uv lock --upgrade` takes the updates
```

`uv.lock` is not published, so users already run the newest `wcwidth`.
Dependabot opens one pull request a month with every update
(`.github/dependabot.yml`), and `task release:commits-and-tag` repeats this
list as a warning, but goes on to commit and tag.

Check the exact `main` you will release, after the last dependency or tool
bump:

```sh
uv sync --locked
task check
task test-all             # every supported Python
task compare-terminals    # after a wcwidth bump: did any width change?
```

## Tagging

On a clean `main` that matches its upstream, with nothing unpushed (the task
refuses otherwise, because CI would never run on those commits):

```sh
task release:commits-and-tag                    # or VERSION_OVERRIDE=vX.Y.Z task ...
```

That commits the release version, makes a signed tag (an editor opens for
its message), and commits the next dev version.  That last commit says
`[ci skip]`, so pushing `main` starts no CI run; `task release:check`
tests the same code.  It never pushes.  Review,
then push `main` first and check the release would build before pushing
the tag:

```sh
git push origin main
task release:check && git push origin vX.Y.Z
```

`task release:check` waits for the run it starts and fails unless that run
passes.  It needs `GH_TOKEN` in the environment and `gh` 2.87 or later.
`task release:check:no-wait` starts the run and returns at once.

The tag push runs `.github/workflows/release.yaml`: it checks the tag
against `pyproject.toml`, runs the tests, drafts a GitHub release, signs
attestations and publishes to PyPI.  Only tags of the form `vX.Y.Z` or
`vX.Y.Z-rcN` start it.  Its build half is `release-build.yaml`, which
`release-check.yaml` also runs, by hand only, publishing nothing and skipping
only the tag comparison.  Green CI is not enough on its own: the runner image
and the Python that `setup-python` picks change between releases with no
commit here.  `task release:check -- REF` checks another branch.  GitHub only
offers manual runs for workflows on the default branch.

There are no macOS runs: the engine does no I/O, so nothing in it depends on
the system.

## Checking the attestations

Each file on PyPI should carry a [PEP 740](https://peps.python.org/pep-0740/)
attestation that this repository's release workflow published it.  The dry
run cannot test the signing, so look after a release:

```sh
curl -fsS -H 'Accept: application/vnd.pypi.simple.v1+json' \
  https://pypi.org/simple/pttui/ | jq -r '.files[] | [.filename, .provenance] | @tsv'
```

Both files of the new version should have a URL.
