"""Build a review-only HTML page from the approved design; no network access."""
import base64
from html.parser import HTMLParser
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "build/lolipop-preview/zhc-preview.html"
PHOTO = "assets/ryuko-ishikawa-portrait.jpg"


class _RobotsCheck(HTMLParser):
    def __init__(self):
        super().__init__()
        self.robots = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "meta" and values.get("name", "").lower() in {"robots", "googlebot"}:
            self.robots.append(values)


def build(source: str, portrait: bytes) -> str:
    if source.count(PHOTO) != 1 or source.lower().count("</head>") != 1:
        raise ValueError("Expected one portrait reference and one document head")
    if not portrait.startswith(b"\xff\xd8\xff"):
        raise ValueError("Expected the supplied JPEG portrait")
    check = _RobotsCheck()
    check.feed(source)
    if check.robots:
        raise ValueError("Review indexing policy must be reviewed before changing existing robots metadata")
    result = source.replace(PHOTO, "data:image/jpeg;base64," + base64.b64encode(portrait).decode("ascii"))
    result = re.sub(r"</head>", '<meta name="robots" content="noindex"></head>', result, count=1, flags=re.I)
    return result


def main():
    page = build((ROOT / "zhc-design.html").read_text(encoding="utf-8"), (ROOT / PHOTO).read_bytes())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(page, encoding="utf-8")
    print("Built review page: build/lolipop-preview/zhc-preview.html")


if __name__ == "__main__":
    main()
