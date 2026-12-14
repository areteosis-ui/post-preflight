# Contributing to Post Preflight

A good first contribution is a small, reproducible edge case. For example,
does the same queue still work after a spreadsheet exports it with a byte
order mark? Start with [the demo](demo/queue.csv) or a tiny synthetic file.
Never include real customer media, unpublished captions, absolute paths
from your computer or an actual review page in a public issue.

## Run locally

Use Python 3.11 or later, from the repository root. No install is needed.

```sh
python3 -m post_preflight --help
python3 -m unittest discover -s tests -v
```

## Before opening a pull request

1. Explain the failure or use case, including what should happen instead.
2. Add a regression test for behavior changes. Use temporary directories
   for generated files and keep the tests offline.
3. Keep runtime dependencies in the Python standard library. Preserve
   existing approvals unless a versioned migration is part of the change.
4. Run the suite and note your Python version and OS. For review-page
   changes, also open the demo in a browser and check a narrow window.
5. Update the README if commands, input rules, or exit codes change.
   Review the diff for personal data before submitting.

Keep the tool focused: a person judges whether an image and caption belong
together. The program checks that the approved pair survives subsequent edits.
