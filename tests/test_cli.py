"""Exercise the public CLI with isolated copies of the documented example."""

import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]


class PreflightCLI(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.directory = Path(workspace.name)
        self.root = self.directory / "my queue"
        shutil.copytree(PROJECT / "demo", self.root)
        self.queue = self.root / "queue.csv"
        self.manifest = self.directory / "approved.json"
        self.report = self.directory / "review.html"
        with self.queue.open(encoding="utf-8", newline="") as f:
            self.rows = list(csv.DictReader(f))

    def write(self, rows):
        with self.queue.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["asset_id", "media_path", "caption"])
            writer.writeheader()
            writer.writerows(rows)

    def cli(self, command, *options, expected=0):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "post_preflight", command,
             self.queue, "--root", self.root, *options],
            cwd=PROJECT,
            input="",
            capture_output=True,
            encoding="utf-8",
            timeout=15,
        )
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback (most recent call last)", output)
        self.assertEqual(result.returncode, expected, output)
        return output

    def lock(self, expected=0):
        return self.cli("lock", "--out", self.manifest, "--yes", expected=expected)

    def check(self, expected=0):
        return self.cli("check", "--against", self.manifest, expected=expected)

    def snapshot(self):
        return {
            p.relative_to(self.directory): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in self.directory.rglob("*") if p.is_file()
        }

    def test_review_shows_each_asset_and_escapes_caption(self):
        self.rows[0]["caption"] = 'Café 🌞, "hello"\n<script>alert(1)</script> & tea'
        self.write(self.rows)
        self.cli("review", "--out", self.report)
        page = self.report.read_text(encoding="utf-8")
        self.assertIn("Café 🌞", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertNotIn("<script>alert(1)", page)
        for row in self.rows:
            self.assertIn(row["asset_id"], page)
        self.assertGreaterEqual(page.lower().count("<img"), 3)
        self.assertFalse(self.manifest.exists())

    def test_lock_records_expected_hashes_not_caption_text(self):
        self.lock()
        lock = json.loads(self.manifest.read_bytes())
        self.assertEqual(lock["version"], 1)
        self.assertEqual(set(lock["assets"]), {row["asset_id"] for row in self.rows})
        for row in self.rows:
            asset = lock["assets"][row["asset_id"]]
            media = (self.root / row["media_path"]).read_bytes()
            self.assertEqual(asset["media_sha256"], hashlib.sha256(media).hexdigest())
            self.assertEqual(asset["caption_sha256"],
                             hashlib.sha256(row["caption"].encode()).hexdigest())
            self.assertNotIn(row["caption"], self.manifest.read_text(encoding="utf-8"))

    def test_lock_requires_confirmation_and_preserves_existing_approval(self):
        self.cli("lock", "--out", self.manifest, expected=2)
        self.assertFalse(self.manifest.exists())
        self.lock()
        before = self.manifest.read_bytes()
        self.rows[0]["caption"] = "New caption"
        self.write(self.rows)
        self.lock(expected=2)
        self.assertEqual(before, self.manifest.read_bytes())

    def test_check_is_read_only_and_reports_both_swapped_ids(self):
        self.lock()
        before = self.snapshot()
        self.check()
        self.assertEqual(self.snapshot(), before)
        self.queue = self.root / "swapped.csv"
        before = self.snapshot()
        output = self.check(expected=1)
        self.assertIn("mug-01", output)
        self.assertIn("bike-02", output)
        self.assertEqual(self.snapshot(), before)

    def test_row_reorder_and_same_content_rename_pass(self):
        self.lock()
        row = self.rows[1]
        new_name = "media/bicyclette bleue #2.png"
        (self.root / row["media_path"]).rename(self.root / new_name)
        row["media_path"] = new_name
        self.write(reversed(self.rows))
        self.check()

    def test_multiline_utf8_bom_and_line_endings(self):
        self.rows[0]["caption"] = 'One, "two"\r\n☕ नमस्ते'
        self.write(self.rows)
        self.queue.write_bytes(b"\xef\xbb\xbf" + self.queue.read_bytes())
        self.lock()
        for separator in ("\n", "\r"):
            with self.subTest(separator=separator):
                self.rows[0]["caption"] = f'One, "two"{separator}☕ नमस्ते'
                self.write(self.rows)
                self.check()
        self.rows[0]["caption"] += " "
        self.write(self.rows)
        self.check(expected=1)

    def test_changed_media_same_path_and_size(self):
        self.lock()
        media = self.root / self.rows[1]["media_path"]
        original = media.read_bytes()
        media.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
        self.assertIn("bike-02", self.check(expected=1))

    def test_missing_media_fails_check_and_cannot_be_approved(self):
        self.lock()
        (self.root / self.rows[2]["media_path"]).unlink()
        self.assertIn("chair-03", self.check(expected=1))
        self.manifest = self.directory / "second.json"
        self.lock(expected=2)
        self.assertFalse(self.manifest.exists())
        self.cli("review", "--out", self.report, expected=2)
        self.assertFalse(self.report.exists())

    def test_removed_and_unapproved_ids(self):
        self.lock()
        self.write(self.rows[1:])
        self.assertIn("mug-01", self.check(expected=1))
        shutil.copyfile(self.root / self.rows[0]["media_path"], self.root / "new.png")
        extra = dict(asset_id="mug-04", media_path="new.png", caption="Another cup.")
        self.write([*self.rows, extra])
        self.assertIn("mug-04", self.check(expected=1))

    def test_duplicate_ids_are_invalid_even_after_approval(self):
        self.lock()
        self.write([*self.rows, self.rows[0]])
        self.check(expected=2)
        self.manifest = self.directory / "second.json"
        self.lock(expected=2)
        self.assertFalse(self.manifest.exists())

    def test_invalid_csv_is_not_a_mismatch(self):
        self.lock()
        for data in (
            b"asset_id,media_path\nabc,missing.png\n",
            b"asset_id,media_path,caption\nabc,123,hello,there\n",
            b"asset_id,media_path,caption\nabc,123,\"unclosed",
            b"asset_id,media_path,caption\nabc,123,\xff\n",
        ):
            with self.subTest(data=data):
                self.queue.write_bytes(data)
                self.check(expected=2)

    def test_unsafe_paths_rejected_even_if_the_file_exists(self):
        outside = self.directory / "outside.png"
        outside.write_bytes(b"sample")
        for path in ("../outside.png", str(outside)):
            with self.subTest(path=path):
                self.rows[0]["media_path"] = path
                self.write(self.rows)
                self.lock(expected=2)
                self.assertFalse(self.manifest.exists())

    def test_symlink_cannot_escape_media_root(self):
        outside = self.directory / "outside.png"
        outside.write_bytes(b"sample")
        try:
            (self.root / "link.png").symlink_to(outside)
        except (NotImplementedError, OSError):
            self.skipTest("Creating a symlink is not allowed on this system")
        self.rows[0]["media_path"] = "link.png"
        self.write(self.rows)
        self.lock(expected=2)
        self.assertFalse(self.manifest.exists())

    def test_missing_or_bad_approval_file_is_an_input_error(self):
        self.check(expected=2)
        for content in (b"{", b"[]", b'{"version":99,"assets":{}}'):
            with self.subTest(content=content):
                self.manifest.write_bytes(content)
                self.check(expected=2)


if __name__ == "__main__":
    unittest.main()
