
import json
import hashlib
import html
import re
import textwrap

from pathlib import Path
from datetime import datetime, timezone, timedelta
from build_articles import article_html, safe_http_url


ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "country/australia"

DRAFTS = BASE / "editorial-drafts.json"
QUEUE = BASE / "scheduled-news.json"
PUBLISHED = BASE / "home-news.json"
STATE = BASE / "telegram-state.json"

SITE = "https://revenueinfotech.com"
PREFIX = "/country/australia"


def read(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def save(path, data):
    path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


def article_id(article):

    source = str(
        article.get("originalUrl")
        or article.get("url")
        or article.get("title")
    ).split("?")[0].split("#")[0].rstrip("/")

    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()[:24]


def parse_date(value):

    try:
        date = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        return date if date.tzinfo else None

    except (ValueError, TypeError):

        return None


def generate_image(article, aid):

    folder = BASE / "images"

    folder.mkdir(
        parents=True,
        exist_ok=True
    )

    title = str(article["title"])

    category = str(
        article.get("category", "Technology")
    )

    colors = {
        "Artificial Intelligence": "#7c3aed",
        "Security": "#0891b2",
        "Cybersecurity": "#0891b2",
        "Cloud Computing": "#2563eb",
        "Startups": "#059669",
        "Software": "#4f46e5",
        "Hardware": "#0284c7",
        "Enterprise Technology": "#0d9488",
        "Telecommunications": "#6366f1"
    }

    accent = colors.get(
        category,
        "#2563eb"
    )

    lines = textwrap.wrap(
        title,
        width=36
    )

    if len(lines) > 5:

        lines = lines[:5]
        lines[-1] += "..."

    title_svg = ""

    for index, line in enumerate(lines):

        title_svg += (
            f'<text x="65" y="{230 + index * 65}" '
            f'font-size="47" font-weight="bold" '
            f'fill="white">'
            f'{html.escape(line)}</text>'
        )

    svg = f"""
<svg xmlns="http://www.w3.org/2000/svg"
     width="1200" height="675"
     viewBox="0 0 1200 675">

<rect width="1200" height="675"
      fill="#111827"/>

<circle cx="1040" cy="310" r="210"
        fill="{accent}" opacity="0.15"/>

<circle cx="1040" cy="310" r="150"
        fill="none" stroke="{accent}"
        stroke-width="3"/>

<rect x="65" y="45" width="55" height="10"
      fill="#012169"/>

<rect x="120" y="45" width="55" height="10"
      fill="#ffffff"/>

<rect x="175" y="45" width="55" height="10"
      fill="#e4002b"/>

<g font-family="Arial, sans-serif">

<text x="65" y="105" fill="white"
      font-size="25" letter-spacing="3">
REVENUEINFOTECH | AUSTRALIA
</text>

<text x="65" y="165" fill="{accent}"
      font-size="24" font-weight="bold">
{html.escape(category.upper())}
</text>

{title_svg}

<line x1="65" y1="590"
      x2="1135" y2="590"
      stroke="#475569"/>

<text x="65" y="630"
      fill="#cbd5e1"
      font-size="19">
EDITORIAL ILLUSTRATION - NOT A NEWS PHOTOGRAPH
</text>

</g>
</svg>
"""

    (folder / f"{aid}.svg").write_text(
        svg,
        encoding="utf-8"
    )

    return f"{SITE}{PREFIX}/images/{aid}.svg"


def main():

    drafts = read(DRAFTS)
    queue = read(QUEUE)
    published = read(PUBLISHED)
    state = read(STATE)

    now = datetime.now(timezone.utc)

    last = parse_date(
        queue.get("lastReleasedAt")
    )

    if last and now - last < timedelta(minutes=10):

        print("Australia publication cooldown active.")
        return

    approved_ids = set(
        state.get("approvedIds", [])
    )

    rejected_ids = set(
        state.get("rejectedIds", [])
    )

    published_items = published.setdefault(
        "items", []
    )

    existing_ids = {
        article_id(a)
        for a in published_items
    }

    draft_map = {
        article_id(a): a
        for a in drafts.get("items", [])
    }

    remaining = []
    released = 0

    for article in queue.get("items", []):

        aid = article_id(article)
        draft = draft_map.get(aid)

        if aid in rejected_ids:
            continue

        if aid in existing_ids:
            continue

        due = parse_date(
            article.get("publishAt")
        )

        if (
            released >= 10
            or article.get("countryCode") != "AU"
            or article.get("status") != "scheduled"
            or article.get("editorApproved") is not True
            or aid not in approved_ids
            or not draft
            or draft.get("status") != "scheduled"
            or draft.get("editorApproved") is not True
            or draft.get("countryCode") != "AU"
            or not due
            or due > now
        ):

            remaining.append(article)
            continue

        body = str(
            article.get("articleBody", "")
        )

        url = str(
            article.get("originalUrl")
            or article.get("url")
            or ""
        )

        if (
            len(body) < 600
            or len(body.split()) < 150
            or not article.get("title")
            or not article.get("summary")
            or not safe_http_url(url)
        ):

            remaining.append(article)
            continue

        slug = re.sub(
            r"[^a-z0-9]+",
            "-",
            article["title"].lower()
        ).strip("-")[:70].rstrip("-")

        slug = (
            f"{slug or 'technology-news'}-"
            f"{aid[:12]}"
        )

        article.update({
            "id": aid,
            "slug": slug,
            "url": url,
            "status": "published",
            "editorApproved": True,
            "published": now.isoformat(),
            "section": "latest"
        })

        article["image"] = generate_image(
            article,
            aid
        )

        folder = BASE / "articles" / slug

        folder.mkdir(
            parents=True,
            exist_ok=True
        )

        page = article_html(
            article,
            slug
        )

        page = page.replace(
            f"{SITE}/articles/{slug}/",
            f"{SITE}{PREFIX}/articles/{slug}/"
        )

        page = page.replace(
            'href="/articles/"',
            'href="/country/australia/"'
        )

        page = page.replace(
            f'src="{article["image"]}"',
            f'src="{PREFIX}/images/{aid}.svg"'
        )

        page = page.replace(
            "index,follow,max-image-preview:large",
            "noindex,follow"
        )

        (folder / "index.html").write_text(
            page,
            encoding="utf-8"
        )

        published_items.insert(
            0,
            article
        )

        existing_ids.add(aid)

        draft_map[aid].update({
            "status": "published",
            "published": now.isoformat(),
            "slug": slug,
            "image": article["image"]
        })

        released += 1

    queue["items"] = remaining

    if released:

        queue["lastReleasedAt"] = now.isoformat()

        published["updated"] = now.isoformat()
        published["country"] = "Australia"
        published["countryCode"] = "AU"
        published["editorApproved"] = True

        save(PUBLISHED, published)
        save(DRAFTS, drafts)

    save(QUEUE, queue)

    print(
        f"Released Australia articles: {released}"
    )

    print(
        f"Remaining queued articles: {len(remaining)}"
    )


if __name__ == "__main__":
    main()
