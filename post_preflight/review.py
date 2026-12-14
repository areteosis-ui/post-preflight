"""Render a self-contained review sheet that references media on local disk."""

from html import escape

from .core import Post

_IMAGES = {".avif", ".bmp", ".gif", ".jpeg", ".jpg", ".png", ".webp"}
_VIDEOS = {".m4v", ".mov", ".mp4", ".ogv", ".webm"}

_HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file:;
    media-src file:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Queue review · Post Preflight</title>
<style>
* { box-sizing: border-box }
body { margin: 0; background: #f6f5f0; color: #202b30; font: 16px/1.5 system-ui, sans-serif }
main { margin: auto; width: min(1140px, 92vw); padding: 40px 0 }
header { display: flex; align-items: center; justify-content: space-between;
         padding-bottom: 16px; border-bottom: 2px solid; gap: 16px }
.brand { font-weight: 800; letter-spacing: -.04em; font-size: 21px }
.mark { color: #246d53; margin-right: 8px; letter-spacing: -.1em }
small, code, .index { font: 14px/1.5 ui-monospace, monospace }
small { color: #246d53; text-align: right }
h1 { font: 500 clamp(36px, 5vw, 56px)/1.1 Georgia, serif; margin: 36px 0 8px;
     letter-spacing: -.04em }
p { margin: 0 }
section { margin: 26px 0; display: grid; gap: 18px; align-items: start;
          grid-template-columns: repeat(auto-fill, minmax(min(310px, 100%), 1fr)) }
article { background: #fff; border: 1px solid #dcdfd9; border-radius: 14px;
          overflow: hidden; overflow-wrap: anywhere; break-inside: avoid }
h2 { font-size: 16px; margin: 0; padding: 16px 20px; display: flex; align-items: baseline }
.index { color: #246d53; margin-right: 12px }
figure { margin: 0; background: #eeede7; display: grid; place-items: center }
img, video { display: block; max-height: 62vh; width: 100%; object-fit: contain }
.caption { padding: 20px; white-space: pre-wrap; font-size: 18px }
code { display: block; margin: 0 20px; padding: 12px 0; border-top: 1px solid #e8e9e6 }
code, footer, figure p { color: #526268 }
figure p { padding: 28px 14px }
footer { font-size: 14px; padding-top: 14px; border-top: 1px solid #cbd0c8 }
</style>
</head>
"""


def _card(post: Post, index: int) -> str:
    # Resolve before rendering; treat all user-supplied values as plain text.
    with post.file.open("rb"):
        pass  # Fail before writing HTML if any file is missing or unreadable.
    url = escape(post.file.as_uri())
    suffix = post.file.suffix.lower()
    name = escape(post.media_path)
    if suffix in _IMAGES:
        preview = f'<img src="{url}" alt="{name}" loading="lazy">'
    elif suffix in _VIDEOS:
        preview = f'<video src="{url}" controls preload="metadata" aria-label="{name}"></video>'
    else:
        preview = "<p>No preview. Check the file on disk.</p>"
    return f"""<article>
<h2><span class="index">{index:02}</span><bdi>{escape(post.asset_id)}</bdi></h2>
<figure>{preview}</figure>
<p class="caption" dir="auto">{escape(post.caption)}</p>
<code>{name}</code>
</article>"""


def render_review(posts: dict[str, Post]) -> str:
    cards = "\n".join(_card(post, i) for i, post in enumerate(posts.values(), 1))
    count = f"{len(posts)} post" + ("s" if len(posts) != 1 else "")
    return f"""{_HEAD}<body>
<main>
<header><div class="brand"><span class="mark" aria-hidden="true">///</span> Post Preflight</div>
<small>Local review · {count}</small></header>
<h1>Check each pairing.</h1>
<p>Read the caption beside each file. Play videos through the last frame.</p>
<section aria-label="Queued posts">
{cards}
</section>
<footer>Captions are a snapshot. Media loads from disk. If anything changes, generate a new
review before locking the queue.</footer>
</main>
</body>
</html>
"""
