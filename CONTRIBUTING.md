# Contributing

Start with a reproducible difference in two builds of the same release.
A tiny pair of synthetic `.whl.metadata` files is ideal. Keep package names,
index URLs and dependencies private if you lack permission to share them.
For public wheels, a link to the exact release, both filenames, the
expected behavior, the observed output and the Python and packaging
versions are usually sufficient.

1. Create a virtual environment and run `python -m pip install -e .`.
2. Add a focused test under `tests/` that fails before the change.
3. Run `python -m unittest discover -s tests -v` and show the before/after.
4. If marker projections change, include one profile on which the
   difference matters and a control on which it should disappear.

Keep default analysis offline. Discuss any change to normalization or
exit codes before relying on it in CI. Identify material AI assistance
and describe what you actually ran. Issues and patches are welcome in
English or Chinese.
