
import os
import json
import hashlib
import urllib.request
import subprocess
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "country/germany"

TOKEN = os.environ["TELEGRAM_GERMANY_BOT_TOKEN"]
CHAT_ID = int(os.environ["TELEGRAM_GERMANY_CHAT_ID"])

DRAFTS = BASE / "editorial-drafts.json"
STATE = BASE / "telegram-state.json"
QUEUE = BASE / "scheduled-news.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def now():
    return datetime.now(timezone.utc).isoformat()


def telegram(method, payload):
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/{method}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError("Telegram API request failed")

    return result["result"]


def send(text, keyboard=None):
    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "link_preview_options": {
            "is_disabled": True
        }
    }

    if keyboard:
        payload["reply_markup"] = {
            "inline_keyboard": keyboard
        }

    return telegram("sendMessage", payload)


def article_id(article):
    source = str(
        article.get("originalUrl")
        or article.get("url")
        or article.get("title")
    ).split("?")[0].split("#")[0].rstrip("/")

    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()[:24]


def persist(drafts, state, queue):
    save(DRAFTS, drafts)
    save(STATE, state)
    save(QUEUE, queue)

    subprocess.run([
        "git", "add",
        str(DRAFTS), str(STATE), str(QUEUE)
    ], cwd=ROOT, check=True)

    result = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        cwd=ROOT
    )

    if result.returncode == 1:
        subprocess.run([
            "git", "commit", "-m",
            "Update Germany editorial review state"
        ], cwd=ROOT, check=True)

        subprocess.run([
            "git", "push", "origin",
            "HEAD:international-news-v2"
        ], cwd=ROOT, check=True)

    elif result.returncode != 0:
        raise RuntimeError("Git state check failed")


def main():
    drafts = read(DRAFTS)
    state = read(STATE)
    queue = read(QUEUE)

    state.setdefault("offset", 0)
    state.setdefault("notifiedIds", [])
    state.setdefault("approvedIds", [])
    state.setdefault("rejectedIds", [])

    articles = drafts.get("items", [])
    queue.setdefault("items", [])

    updates = telegram("getUpdates", {
        "offset": state["offset"],
        "timeout": 0,
        "allowed_updates": ["callback_query"]
    })

    for update in updates:
        callback = update.get("callback_query", {})
        message = callback.get("message", {})
        sender = callback.get("from", {}).get("id")
        chat = message.get("chat", {}).get("id")

        state["offset"] = update["update_id"] + 1

        if sender != CHAT_ID or chat != CHAT_ID:
            continue

        action, _, aid = callback.get(
            "data", ""
        ).partition(":")

        if action not in ("approve", "reject"):
            continue

        article = next((
            a for a in articles
            if article_id(a) == aid
            and a.get("countryCode") == "DE"
            and a.get("status") == "draft"
        ), None)

        if article is None:
            continue

        if aid in state["approvedIds"]:
            continue

        if aid in state["rejectedIds"]:
            continue

        if action == "approve":
            article["status"] = "scheduled"
            article["editorApproved"] = True
            article["approvedAt"] = now()
            article["publishAt"] = now()

            if not any(
                article_id(a) == aid
                for a in queue["items"]
            ):
                queue["items"].append(dict(article))

            state["approvedIds"].append(aid)

            confirmation = (
                "✅ Germany article approved.\n\n"
                + article["title"]
                + "\n\nAdded to publication queue."
            )

        else:
            article["status"] = "rejected"
            article["editorApproved"] = False
            article["rejectedAt"] = now()

            state["rejectedIds"].append(aid)

            confirmation = (
                "❌ Germany article rejected.\n\n"
                + article["title"]
            )

        persist(drafts, state, queue)

        try:
            telegram("answerCallbackQuery", {
                "callback_query_id": callback["id"]
            })
        except Exception:
            print("Callback acknowledgement expired.")

        send(confirmation)

    persist(drafts, state, queue)

    notified = set(state["notifiedIds"])
    approved = set(state["approvedIds"])
    rejected = set(state["rejectedIds"])

    eligible = [
        article for article in articles
        if article.get("countryCode") == "DE"
        and article.get("status") == "draft"
        and not article.get("editorApproved")
        and article_id(article) not in notified
        and article_id(article) not in approved
        and article_id(article) not in rejected
    ]

    for article in eligible[:10]:
        aid = article_id(article)

        text = (
            "🇩🇪 RevenueInfoTech Germany\n\n"
            f"Title: {article.get('title', '')}\n\n"
            f"Category: {article.get('category', '')}\n\n"
            f"Summary:\n{article.get('summary', '')}\n\n"
            f"Full Article:\n"
            f"{article.get('articleBody', '')}\n\n"
            f"Source:\n{article.get('originalUrl', '')}"
        )

        for start in range(0, len(text), 1800):
            send(text[start:start + 1800])

        send(
            "Review the source and article before approving.",
            [[
                {
                    "text": "✅ Approve",
                    "callback_data": f"approve:{aid}"
                },
                {
                    "text": "❌ Reject",
                    "callback_data": f"reject:{aid}"
                }
            ]]
        )

        state["notifiedIds"].append(aid)
        persist(drafts, state, queue)

    print("Germany Telegram review completed.")


if __name__ == "__main__":
    main()
