# Post Preflight

**Catch a caption swap before you publish.** Review a CSV of media and
captions, save the pairs you approve, then check the final export against
that snapshot. Everything runs locally with Python 3.11+ and its standard
library. No accounts, uploads, or API keys.

| Media | Approved caption | After a caption swap |
| --- | --- | --- |
| <img src="demo/media/red-mug.png" width="112" alt="Red coffee mug"> | One last cup before the road. | The best part of the ride was the long way home. |
| <img src="demo/media/blue-bike.png" width="112" alt="Blue bicycle"> | The best part of the ride was the long way home. | One last cup before the road. |

Post Preflight catches both changes, even though every file exists and every
caption is spelled correctly. **It won't catch an incorrect pairing you
approved in the first place.** That's what the visual review is for.

## Try the swap

On macOS or Linux, [download the v0.1.0 source ZIP](https://github.com/areteosis-ui/post-preflight/archive/refs/tags/v0.1.0.zip) and unzip it. If you unzipped it in Downloads, open Terminal and run:

```sh
cd ~/Downloads/post-preflight-0.1.0
python3 --version
```

Use Python 3.11 or newer. If you unzipped elsewhere, change into that extracted folder instead. If you cloned the repository, change into your clone. Run the commands below from the folder containing this README; you do not need to install the package.

```sh
python3 -m post_preflight review demo/queue.csv --root demo --out review.html
```

Open `review.html` in a browser. Check the mug, bicycle and chair against
their captions. If the pairs are correct, lock the same unchanged queue
and check it:

```sh
python3 -m post_preflight lock demo/queue.csv --root demo --out approved.json --yes
python3 -m post_preflight check demo/queue.csv --root demo --against approved.json
```

Expected: `OK: 3 posts match the approval.` Now use the export with the first
two captions swapped:

```sh
python3 -m post_preflight check demo/swapped.csv --root demo --against approved.json
```

This time the command intentionally exits with status **1**:

```text
mug-01: caption changed
bike-02: caption changed
```

The chair still matches. Sorting **whole rows** also works: the check follows
the asset ID, not the row number.

## Use your own queue

Export a UTF-8 CSV (an optional BOM is fine) with exactly these three columns,
in any order. Use normal CSV quoting for commas, quotes and multiline captions.

```csv
asset_id,media_path,caption
ride-01,photos/bridge.jpg,"A long ride, a short break."
ride-02,clips/home.mp4,Almost home.
```

- **asset_id:** a unique, printable, nonempty identifier without surrounding
  whitespace. Keep the ID with its post across exports.
- **media_path:** a local file relative to `--root`, not the CSV directory.
  Use forward slashes. Parent segments (`..`), backslashes, and colons are
  rejected. Pick a dedicated media folder. Paths must stay inside it,
  including after resolving symlinks.
- **caption:** nonblank text. Line endings are normalized to LF. Spaces,
  punctuation, and other edits count as changes.

Run review, lock, and check with your own CSV and media root.
Review in a browser that can play your media. If a preview isn't available,
open the original file before approving it. Keep the queue and files still
between review and lock: `lock` reads the inputs again, not the HTML.

### What the check protects

The version 1 JSON manifest stores each asset ID with separate SHA-256
digests for media bytes and caption text. Renaming a file and updating the
CSV path is fine if the bytes match. Re-encoding a video, even with no
visible difference, changes its bytes. The check also flags missing files
and IDs added to or removed from the queue.

| Exit | Meaning |
| --- | --- |
| 0 | Review or lock written, or check matched |
| 1 | Check found a difference or missing media |
| 2 | Invalid input or command error |

If a change was intentional, **review it again** and write a new approval,
for example `approved-v2.json`. Review and lock refuse to overwrite files.
Keep the approved manifest separate from editable exports. It isn't signed:
someone who can rewrite both the queue and manifest can defeat the check.
The check covers the files you supply, not the contents of a scheduling app.

Keep real queues, manifests, and review pages private. The HTML includes
caption text and local file references. No social platform is contacted.

## Optional installation

From the repository root, inside a virtual environment:

```sh
python3 -m pip install .
post-preflight --help
```

Installation may download build tools. Running directly from the checkout
does not require them.

[Contributing and tests](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
