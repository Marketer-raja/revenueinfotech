
import time
import urllib.error
import os
import json
import hashlib
import urllib.request
import subprocess

from pathlib import Path
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parent.parent

BASE = ROOT / "country/australia"

DRAFTS = BASE / "editorial-drafts.json"
STATE = BASE / "telegram-state.json"
QUEUE = BASE / "scheduled-news.json"

TOKEN = os.environ["TELEGRAM_AUSTRALIA_BOT_TOKEN"]
CHAT_ID = int(os.environ["TELEGRAM_AUSTRALIA_CHAT_ID"])


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def article_id(a):
    source = str(
        a.get("originalUrl")
        or a.get("url")
        or a.get("title")
    ).split("?")[0].split("#")[0].rstrip("/")

    return hashlib.sha256(
        source.encode()
    ).hexdigest()[:24]


def fingerprint(a):
    return hashlib.sha256(
        json.dumps(
            a,
            sort_keys=True,
            ensure_ascii=False
        ).encode()
    ).hexdigest()


def telegram(method, payload):

    max_attempts = 5

    for attempt in range(max_attempts):

        delay = 5 * (2 ** attempt)

        req = urllib.request.Request(
            f"https://api.telegram.org/bot{TOKEN}/{method}",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json"
            },
            method="POST"
        )

        try:

            with urllib.request.urlopen(
                req, timeout=60
            ) as response:

                result = json.loads(response.read())

            if not result.get("ok"):
                raise RuntimeError(
                    f"Telegram {method} rejected the request"
                )

            return result["result"]

        except urllib.error.HTTPError as exc:

            code = exc.code

            if code == 429:

                try:
                    data = json.loads(exc.read())

                    delay = max(
                        delay,
                        int(
                            data.get("parameters", {})
                            .get("retry_after", 10)
                        )
                    )

                except Exception:
                    pass

            elif code not in (500, 502, 503, 504):

                raise RuntimeError(
                    f"Telegram {method}: HTTP {code}"
                ) from None

            error = f"HTTP {code}"

        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError
        ) as exc:

            error = type(exc).__name__

        if attempt == max_attempts - 1:

            raise RuntimeError(
                f"Telegram {method} failed "
                f"after {max_attempts} attempts: {error}"
            ) from None

        print(
            f"Telegram {method}: {error}. "
            f"Retrying in {delay} seconds.",
            flush=True
        )

        time.sleep(delay)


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


def persist(drafts, state, queue):

    for path, data in [
        (DRAFTS, drafts),
        (STATE, state),
        (QUEUE, queue)
    ]:

        path.write_text(
            json.dumps(
                data,
                ensure_ascii=False,
                indent=2
            ) + "\n",
            encoding="utf-8"
        )

    subprocess.run(
        [
            "git",
            "add",
            str(DRAFTS),
            str(STATE),
            str(QUEUE)
        ],
        cwd=ROOT,
        check=True
    )

    code = subprocess.run(
        [
            "git",
            "diff",
            "--cached",
            "--quiet"
        ],
        cwd=ROOT
    ).returncode

    if code == 1:

        subprocess.run(
            [
                "git",
                "commit",
                "-m",
                "Update Australia bulk editorial review"
            ],
            cwd=ROOT,
            check=True
        )

        subprocess.run(
            [
                "git",
                "push",
                "origin",
                "HEAD:international-news-v2"
            ],
            cwd=ROOT,
            check=True
        )

    elif code != 0:

        raise RuntimeError(
            "Git state check failed"
        )


def eligible(a, state):

    aid = article_id(a)

    return (
        a.get("countryCode") == "AU"
        and a.get("status") == "draft"
        and not a.get("editorApproved")
        and aid not in state["approvedIds"]
        and aid not in state["rejectedIds"]
        and bool(a.get("title"))
        and bool(a.get("summary"))
        and len(
            str(a.get("articleBody", "")).split()
        ) >= 150
        and len(
            str(a.get("articleBody", ""))
        ) >= 600
        and str(
            a.get("originalUrl")
            or a.get("url")
            or ""
        ).startswith("https://")
    )


def chunks(text):

    while len(text) > 1800:

        pos = text.rfind("\n", 0, 1800)

        if pos < 900:
            pos = text.rfind(" ", 0, 1800)

        if pos < 900:
            pos = 1800

        yield text[:pos]

        text = text[pos:].lstrip()

    if text:
        yield text


def acknowledge(callback, text):

    try:

        telegram(
            "answerCallbackQuery",
            {
                "callback_query_id": callback["id"],
                "text": text
            }
        )

    except Exception:

        print(
            "Callback acknowledgement unavailable."
        )


def main():

    drafts = read(DRAFTS)
    state = read(STATE)
    queue = read(QUEUE)

    for key, value in [
        ("offset", 0),
        ("notifiedIds", []),
        ("approvedIds", []),
        ("rejectedIds", []),
        ("activeBatch", None)
    ]:

        state.setdefault(key, value)

    queue.setdefault("items", [])

    articles = drafts["items"]

    lookup = {
        article_id(a): a
        for a in articles
    }

    updates = telegram(
        "getUpdates",
        {
            "offset": state["offset"],
            "timeout": 0,
            "allowed_updates": [
                "callback_query"
            ]
        }
    )

    print(
        f"Australia Telegram updates received: "
        f"{len(updates)}"
    )

    for update in updates:

        cb = update.get(
            "callback_query", {}
        )

        state["offset"] = (
            update["update_id"] + 1
        )

        if (
            cb.get("from", {}).get("id") != CHAT_ID
            or cb.get("message", {})
            .get("chat", {})
            .get("id") != CHAT_ID
        ):

            persist(drafts, state, queue)
            continue

        action, _, bid = cb.get(
            "data", ""
        ).partition(":")

        batch = state["activeBatch"]

        if (
            action not in (
                "batchapprove",
                "batchreject"
            )
            or not batch
            or batch["id"] != bid
            or not batch.get("ready")
        ):

            persist(drafts, state, queue)

            acknowledge(
                cb,
                "Old or inactive review. "
                "Use the latest batch."
            )

            continue

        selected = [
            lookup.get(aid)
            for aid in batch["ids"]
        ]

        if any(
            a is None
            or not eligible(a, state)
            or fingerprint(a)
            != batch["fingerprints"][article_id(a)]
            for a in selected
        ):

            state["activeBatch"] = None

            persist(drafts, state, queue)

            acknowledge(
                cb,
                "Drafts changed. Review the new batch."
            )

            send(
                "Australia batch changed; "
                "no articles were approved. "
                "A fresh review is required."
            )

            continue

        stamp = now()

        for a in selected:

            aid = article_id(a)

            if action == "batchapprove":

                a.update(
                    status="scheduled",
                    editorApproved=True,
                    approvedAt=stamp,
                    publishAt=stamp
                )

                if not any(
                    article_id(q) == aid
                    for q in queue["items"]
                ):

                    queue["items"].append(
                        dict(a)
                    )

                state["approvedIds"].append(aid)

            else:

                a.update(
                    status="rejected",
                    editorApproved=False,
                    rejectedAt=stamp
                )

                state["rejectedIds"].append(aid)

        state["notifiedIds"] = list(
            dict.fromkeys(
                state["notifiedIds"]
                + batch["ids"]
            )
        )

        state["activeBatch"] = None

        persist(drafts, state, queue)

        acknowledge(
            cb,
            "Decision saved"
        )

        send(
            f"🇦🇺 {len(selected)} Australia articles "
            + (
                "approved and added to the "
                "publication queue."
                if action == "batchapprove"
                else "rejected."
            )
        )

        print(
            f"Australia batch processed: "
            f"{len(selected)} articles."
        )

        return

    persist(drafts, state, queue)

    batch = state["activeBatch"]

    if batch and batch.get("ready"):

        print(
            "Existing Australia batch "
            "awaiting decision."
        )

        return

    if not batch:

        candidates = []
        seen = set()

        for a in articles:

            aid = article_id(a)

            if (
                eligible(a, state)
                and aid not in seen
            ):

                candidates.append(a)
                seen.add(aid)

        candidates = candidates[:10]

        if not candidates:

            print(
                "No eligible Australia drafts."
            )

            return

        ids = [
            article_id(a)
            for a in candidates
        ]

        batch = {
            "id": os.urandom(12).hex(),
            "ids": ids,
            "fingerprints": {
                article_id(a): fingerprint(a)
                for a in candidates
            },
            "sent": 0,
            "ready": False
        }

        state["activeBatch"] = batch

        persist(drafts, state, queue)

    selected = [
        lookup.get(aid)
        for aid in batch["ids"]
    ]

    if any(
        a is None
        or not eligible(a, state)
        or fingerprint(a)
        != batch["fingerprints"][article_id(a)]
        for a in selected
    ):

        state["activeBatch"] = None

        persist(drafts, state, queue)

        print(
            "Drafts changed; run again "
            "for a new review."
        )

        return

    for i in range(
        batch["sent"], len(selected)
    ):

        a = selected[i]

        text = (
            f"🇦🇺 Australia article "
            f"{i + 1}/{len(selected)}\n\n"
            f"{a['title']}\n\n"
            f"{a['summary']}\n\n"
            f"{a['articleBody']}\n\n"
            f"Category: "
            f"{a.get('category', 'Technology')}\n\n"
            f"Source: "
            f"{a.get('originalUrl') or a.get('url')}"
        )

        for part in chunks(text):

            send(part)

        batch["sent"] = i + 1

        persist(drafts, state, queue)

    count = len(selected)

    summary = (
        "🇦🇺 Australia — Bulk editorial review\n\n"
        + f"{count} articles ready for review.\n\n"
        + "\n".join(
            f'{i + 1}. {a["title"][:180]}'
            for i, a in enumerate(selected)
        )
        + "\n\nVerify every article and source "
        "before approving."
    )

    send(
        summary,
        [
            [
                {
                    "text": f"✅ Approve all {count}",
                    "callback_data":
                        "batchapprove:" + batch["id"]
                },
                {
                    "text": "❌ Reject batch",
                    "callback_data":
                        "batchreject:" + batch["id"]
                }
            ]
        ]
    )

    batch["ready"] = True

    state["notifiedIds"] = list(
        dict.fromkeys(
            state["notifiedIds"] + batch["ids"]
        )
    )

    persist(drafts, state, queue)

    print(
        f"Australia bulk review sent: "
        f"{count} articles."
    )


if __name__ == "__main__":
    main()
