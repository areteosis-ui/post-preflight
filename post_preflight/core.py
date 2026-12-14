"""Read a local publishing queue and compare it with a trusted approval."""

import csv
import hashlib
import json
import re
import stat
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

_COLUMNS = {"asset_id", "media_path", "caption"}
_HASH_FIELDS = {"media_sha256", "caption_sha256"}
_DIGEST = re.compile(r"[0-9a-f]{64}")
_FORMAT_VERSION = 1

Approval = dict[str, dict[str, str]]


@dataclass(frozen=True)
class Post:
    asset_id: str
    media_path: str
    file: Path
    caption: str

    def fingerprints(self) -> dict[str, str]:
        with self.file.open("rb") as media:
            media_hash = hashlib.file_digest(media, "sha256").hexdigest()
        return {
            "media_sha256": media_hash,
            "caption_sha256": hashlib.sha256(self.caption.encode("utf-8")).hexdigest(),
        }


def _valid_id(value: str) -> bool:
    return bool(value and value == value.strip() and value.isprintable())


def _resolve_media(root: Path, name: str) -> Path:
    # Reject foreign absolute paths and traversal even on POSIX.
    win = PureWindowsPath(name)
    if win.anchor or ".." in win.parts or "\\" in name or ":" in name:
        raise ValueError(f"expected relative media_path inside root: {name!r}")
    if not name.strip() or not name.isprintable():
        raise ValueError("empty or invalid media_path")
    try:
        resolved = (root / name).resolve()
    except RuntimeError as error:
        raise ValueError(f"cannot resolve media_path: {name!r}") from error
    if not resolved.is_relative_to(root):
        raise ValueError(f"media_path escapes root: {name!r}")
    try:
        mode = resolved.stat().st_mode
    except FileNotFoundError:
        # Check reports missing media as drift. Review and lock cannot proceed.
        return resolved
    if not stat.S_ISREG(mode):
        raise ValueError(f"expected regular media file: {name!r}")
    return resolved


def read_queue(queue: Path, root: Path) -> dict[str, Post]:
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("--root must be a directory")
    posts = {}
    with queue.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        if len(header) != len(_COLUMNS) or set(header) != _COLUMNS:
            raise ValueError("expected CSV header: asset_id,media_path,caption")
        for fields in reader:
            line = reader.line_num
            if len(fields) != len(header):
                raise ValueError(f"line {line}: expected exactly three fields")
            row = dict(zip(header, fields))
            key = row["asset_id"]
            if not _valid_id(key):
                raise ValueError(f"line {line}: empty or invalid asset_id")
            if key in posts:
                raise ValueError(f"line {line}: duplicate asset_id {key!r}")
            caption = row["caption"].replace("\r\n", "\n").replace("\r", "\n")
            if not caption.strip() or "\x00" in caption:
                raise ValueError(f"line {line}: empty or invalid caption")
            name = row["media_path"]
            posts[key] = Post(key, name, _resolve_media(root, name), caption)
    if not posts:
        raise ValueError("queue has no posts")
    return posts


def serialize_approval(posts: dict[str, Post]) -> str:
    """Keep only IDs and hashes, never raw captions or absolute paths."""
    assets = {key: post.fingerprints() for key, post in posts.items()}
    data = {"version": _FORMAT_VERSION, "assets": assets}
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key in approval: {key!r}")
        result[key] = value
    return result


def read_approval(path: Path) -> Approval:
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
    if not isinstance(data, dict) or set(data) != {"version", "assets"}:
        raise ValueError("invalid approval: expected version and assets")
    if type(data["version"]) is not int or data["version"] != _FORMAT_VERSION:
        raise ValueError("unsupported approval version")
    assets = data["assets"]
    if not isinstance(assets, dict) or not assets:
        raise ValueError("invalid approval: expected nonempty assets object")
    for key, entry in assets.items():
        if not _valid_id(key) or not isinstance(entry, dict) or set(entry) != _HASH_FIELDS:
            raise ValueError(f"invalid approval entry for {key!r}")
        if any(not isinstance(v, str) or not _DIGEST.fullmatch(v) for v in entry.values()):
            raise ValueError(f"invalid SHA-256 digest for {key!r}")
    return assets


def differences(posts: dict[str, Post], approved: Approval) -> list[str]:
    problems = []
    for key in sorted(approved.keys() - posts.keys()):
        problems.append(f"{key}: missing from queue")
    for key, post in posts.items():
        if key not in approved:
            problems.append(f"{key}: unknown asset_id")
            continue
        try:
            current = post.fingerprints()
        except FileNotFoundError:
            problems.append(f"{key}: missing media {post.media_path!r}")
            continue
        for field in ("media", "caption"):
            digest = f"{field}_sha256"
            if current[digest] != approved[key][digest]:
                problems.append(f"{key}: {field} changed")
    return problems
