
import os
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TOKEN = os.environ["TELEGRAM_GERMANY_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_GERMANY_CHAT_ID"]

DRAFT_FILE = ROOT / "country/germany/editorial-drafts.json"


def send_message(text):
    payload = {
        "chat_id": CHAT_ID,
        "text": text
    }

    request = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError("Telegram delivery failed")


def main():
    data = json.loads(
        DRAFT_FILE.read_text(encoding="utf-8")
    )

    drafts = [
        article for article in data.get("items", [])
        if article.get("countryCode") == "DE"
        and article.get("status") == "draft"
        and not article.get("editorApproved")
    ]

    if not drafts:
        print("No Germany drafts available.")
        return

    # Send one article during initial testing.
    article = drafts[0]

    message = (
        "🇩🇪 RevenueInfoTech Germany\n"
        "TEST — Editorial Review\n\n"
        f"Title: {article.get('title', '')}\n\n"
        f"Category: {article.get('category', '')}\n\n"
        f"Summary:\n{article.get('summary', '')}\n\n"
        f"Full Article:\n{article.get('articleBody', '')}\n\n"
        f"Source: {article.get('originalUrl', '')}\n\n"
        "Review the facts before publication."
    )

    for start in range(0, len(message), 1800):
        send_message(message[start:start + 1800])

    print("Germany test article sent successfully.")


if __name__ == "__main__":
    main()
