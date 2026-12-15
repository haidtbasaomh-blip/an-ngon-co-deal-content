#!/usr/bin/env python3
"""Safe RSS -> Buffer queue for An Ngon Co Deal (never PC GIA TOT)."""
import html
from html.parser import HTMLParser
import datetime as dt
import email.utils
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.request
import urllib.error
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
from pathlib import Path

SITE = "https://an-ngon-co-deal.bvthn-1903.chatgpt.site"
FEED = SITE + "/rss.xml"
BUFFER = "https://api.buffer.com"
FOOD_CHANNEL_ID = "6af914e962b70b94b0375e37"  # Verified from logged-in Buffer Food channel settings
STATE = Path(__file__).resolve().parents[1] / "data" / "buffer_food_seen.json"


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.casefold())
                   if not unicodedata.combining(c))


def read_feed(data, diagnostics=None, now=None):
    """Keep the existing publication gate; explain each excluded RSS item.
    A single malformed publication date must not abort the entire feed.
    """
    articles, seen = [], set()
    items = ET.fromstring(data).findall("./channel/item")
    now = now or dt.datetime.now(dt.timezone.utc)
    excluded = {}
    rejected = []
    def reject(reason, url):
        excluded[reason] = excluded.get(reason, 0) + 1
        # Report only a simple public article slug, never arbitrary external URLs.
        match = re.fullmatch(re.escape(SITE) + r"/bai-viet/([a-z0-9-]+)/?", url)
        rejected.append({"reason": reason, "slug": match.group(1) if match else None})
    for node in items:
        url = (node.findtext("link") or "").strip()
        title = " ".join(html.unescape(node.findtext("title") or "").split())
        abstract = re.sub("<[^>]*>", " ", node.findtext("description") or "")
        abstract = " ".join(html.unescape(abstract).split())
        if not re.fullmatch(re.escape(SITE) + r"/bai-viet/[a-z0-9-]+/", url):
            reject("noncanonical_article_url", url)
            continue
        if url in seen:
            reject("duplicate_url", url)
            continue
        if len(title) < 8:
            reject("title_too_short", url)
            continue
        if len(abstract) < 15:
            reject("description_too_short", url)
            continue
        raw_date = node.findtext("pubDate") or ""
        if not raw_date.strip():
            reject("missing_pubdate", url)
            continue
        try:
            published = email.utils.parsedate_to_datetime(raw_date)
            if published is None or published.tzinfo is None:
                reject("timezone_missing", url)
                continue
            published = published.astimezone(dt.timezone.utc)
        except (TypeError, ValueError, OverflowError):
            reject("invalid_pubdate", url)
            continue
        if published > now:
            reject("future_pubdate", url)
            continue
        articles.append({"url": url, "title": title, "summary": abstract[:330],
                         "published": published})
        seen.add(url)
    if diagnostics is not None:
        diagnostics.update({"rssItems": len(items), "parsedEligibleArticles": len(articles),
                            "excludedCounts": excluded, "excludedArticles": rejected})
        assert len(items) == len(articles) + sum(excluded.values())
    return articles

def buffer_article_urls(posts):
    """Match the same Food article despite tracking or a missing trailing slash."""
    urls = set()
    for post in posts:
        for token in re.findall(r'https://[^\s<>"\x27]+', str(post.get("text") or "")):
            try:
                link = urlsplit(token.rstrip(".,;!?)]}"))
            except ValueError:
                continue
            if f"{link.scheme}://{link.netloc.lower()}" != SITE:
                continue
            if re.fullmatch(r"/bai-viet/[a-z0-9-]+/?", link.path):
                urls.add(SITE + link.path.rstrip("/") + "/")
    return urls


def graphql(key, query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    req = urllib.request.Request(
        BUFFER, data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as res:
            output = json.load(res)
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            raise RuntimeError("Buffer API rejected FOOD_BUFFER_API_KEY (401 Unauthorized). Check that GitHub secret stores the full active key, not a masked value, label, or 'Bearer ' prefix.") from None
        raise RuntimeError("Buffer API HTTP error " + str(exc.code) + "; no posts created.") from None
    if output.get("errors"):
        raise RuntimeError("Buffer GraphQL: " + str(output["errors"][0].get("message")))
    return output.get("data") or {}


def ensure_channel(key, channel_id):
    # Official Buffer API flow: account -> organization -> channels.
    account = graphql(key, "query { account { organizations { id } } }").get("account") or {}
    orgs = account.get("organizations") or []
    if len(orgs) != 1:
        raise RuntimeError("Could not verify exactly one Buffer organization. No posts sent.")
    org_id = json.dumps(str(orgs[0]["id"]))
    q = "query { channels(input: { organizationId: " + org_id + " }) { id name service } }"
    channels = graphql(key, q).get("channels") or []
    ch = next((item for item in channels if str(item.get("id")) == channel_id), None)
    if not ch:
        raise RuntimeError("Food Buffer channel ID not found in authenticated organization. No posts sent.")
    if str(ch.get("service") or "").lower() != "facebook":
        raise RuntimeError("Wrong channel type. No posts sent.")
    if "an ngon co deal" not in fold(str(ch.get("name") or "")):
        raise RuntimeError("Wrong Fanpage! Must be An Ngon Co Deal. No posts sent.")
    print("Verified Buffer Facebook food channel by exact ID, service and name.")


def recent_posts(key, channel_id, status):
    """Read paginated Buffer history; fail closed if dedupe cannot inspect it safely.

    Buffer caps a response at 100 items. Looking only at page one risks replaying
    an older Facebook post when the local GitHub ledger is lost or stale.
    """
    organizations = graphql(key, "query { account { organizations { id } } }")
    orgs = (organizations.get("account") or {}).get("organizations") or []
    if len(orgs) != 1:
        raise RuntimeError("Multiple Buffer organizations; cannot select safely.")
    org = json.dumps(str(orgs[0]["id"]))
    channel = json.dumps(channel_id)
    posts = []
    post_ids = set()
    after = None
    used_cursors = set()
    for _ in range(3):  # Hard cap: max 300 historical posts per status; never spin/overuse Free API.
        after_arg = ", after: " + json.dumps(after) if after else ""
        q = ("query { posts(first: 100" + after_arg
             + ", input: {organizationId: " + org
             + ", filter: {status: [" + status + "], channelIds: [" + channel
             + "]}}) { edges { node { id text } } pageInfo { hasNextPage endCursor } } }")
        response = graphql(key, q).get("posts")
        edges = response.get("edges") if isinstance(response, dict) else None
        if not isinstance(edges, list) or len(edges) > 100:
            raise RuntimeError("Buffer post history page is incomplete; no posts created.")
        page = response.get("pageInfo")
        if not isinstance(page, dict) or not isinstance(page.get("hasNextPage"), bool):
            raise RuntimeError("Buffer pagination metadata missing; no posts created.")
        for edge in edges:
            node = edge.get("node") if isinstance(edge, dict) else None
            post_id = node.get("id") if isinstance(node, dict) else None
            if (not isinstance(post_id, str) or not post_id.strip() or "text" not in node
                    or (node["text"] is not None and not isinstance(node["text"], str))):
                raise RuntimeError("Buffer post history contains an incomplete record; no posts created.")
            if post_id in post_ids:
                raise RuntimeError("Buffer post history repeated a post ID; no posts created.")
            post_ids.add(post_id)
            posts.append(node)
        if not page["hasNextPage"]:
            return posts
        cursor = page.get("endCursor")
        if not isinstance(cursor, str) or not cursor or cursor in used_cursors:
            raise RuntimeError("Buffer pagination cursor is missing or repeated; no posts created.")
        used_cursors.add(cursor)
        after = cursor
    raise RuntimeError("Buffer history exceeds safe 300-post audit cap; no posts created.")



class PublicPageMeta(HTMLParser):
    """Only read metadata on a publicly published Food article; do not edit it."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.canonical = ""
        self.canonical_count = 0
        self.og_title = ""
        self.noindex = False

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "link" and tag.lower() != "meta":
            return
        attr = dict((str(k).lower(), str(v or "")) for k, v in attrs)
        if tag.lower() == "link" and "canonical" in attr.get("rel", "").lower().split():
            self.canonical_count += 1
            self.canonical = attr.get("href", "").strip()
        elif tag.lower() == "meta":
            if attr.get("property", "").lower() == "og:title":
                self.og_title = attr.get("content", "").strip()
            if attr.get("name", "").lower() in ("robots", "googlebot"):
                self.noindex |= blocks_indexing(attr.get("content", ""))


def blocks_indexing(value):
    # 'none' alone means noindex,nofollow, unlike max-image-preview:none.
    return bool(re.search(r"(?:^|[\s,;:])noindex(?=$|[\s,;])|(?:^|[,;])\s*(?:googlebot\s*:\s*)?none(?=$|[\s,;])",
                          str(value), re.I))


class RejectArticleRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("Live Food article redirected; no redirect followed")


def open_public_article(req, timeout=20):
    # Do not follow a changed route into another site or an Affiliate redirect.
    return urllib.request.build_opener(RejectArticleRedirects()).open(req, timeout=timeout)


def verify_public_article(url):
    """Fail closed before Buffer creation unless the actual HTML is indexable and canonical."""
    if not re.fullmatch(re.escape(SITE) + r"/bai-viet/[a-z0-9-]+/", url):
        raise RuntimeError("Food URL is outside the approved public article area")
    req = urllib.request.Request(url, headers={"User-Agent": "FoodBufferBridge/1.0"})
    with open_public_article(req, timeout=20) as res:
        if res.status != 200 or res.geturl() != url:
            raise RuntimeError("Live Food article must return direct HTTP 200 at its canonical URL")
        headers = getattr(res, "headers", None)
        robots = headers.get_all("X-Robots-Tag", []) if headers else []
        if any(blocks_indexing(value) for value in robots):
            raise RuntimeError("Live Food article is marked noindex in response headers")
        raw = res.read(500001)
        if len(raw) > 500000:
            raise RuntimeError("Live Food article exceeds safe read limit")
        page = raw.decode("utf-8", errors="replace")
    meta = PublicPageMeta()
    meta.feed(page)
    if meta.noindex or meta.canonical_count != 1 or meta.canonical != url or not meta.og_title:
        raise RuntimeError("Live Food article lacks matching canonical/indexable OG metadata")
    return True


def caption(article):
    return ("🍜 " + article["title"] + "\n\n"
            + article["summary"] + "\n\n"
            + "🔎 Xem bài đầy đủ: " + article["url"] + "\n\n"
            + "#AnNgonCoDeal #AmThucViet #MonNgon")


def report_queue_status(status, detail=""):
    """Write an observable GitHub Actions outcome without leaking credentials or post data.

    A green workflow means a safe audit completed; it does not imply that
    a new Buffer item was scheduled or that Facebook published anything.
    """
    allowed = {
        "hold_publisher", "hold_cutover", "hold_credentials",
        "hold_queue_full", "no_eligible_article", "queued_one", "reconciled_one",
        "hold_existing_review"
    }
    if status not in allowed:
        raise ValueError("Unknown Food Buffer queue status")
    print("FOOD_BUFFER_QUEUE_RESULT=" + status)
    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "")
    if summary_path:
        row = (
            "\n### Food RSS → Buffer: result\n"
            "- Status: **" + status + "**\n"
            "- Facebook post verified as published: **NO** "
            "(Buffer enqueue alone is not publication evidence)\n"
        )
        if detail:
            row += "- Note: " + detail + "\n"
        with open(summary_path, "a", encoding="utf-8") as out:
            out.write(row)


def reconcile_receipt(key, channel, url):
    matches = {}
    for status in ("scheduled", "sent"):
        for existing in recent_posts(key, channel, status):
            if existing.get("id") and url in buffer_article_urls([existing]):
                matches[existing["id"]] = existing
    if len(matches) != 1:
        raise RuntimeError("BUFFER_CREATE_RECEIPT_UNRESOLVED: matching post IDs="
                           + str(len(matches)) + "; create was not retried") from None
    return next(iter(matches.values()))


def save_state(seen, pending=None):
    state = {"schema": 1, "site": SITE, "queued_urls": sorted(seen)}
    if pending is not None:
        state["pending_receipt_url"] = pending
    STATE.parent.mkdir(exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(STATE)


def persist_pending_receipt():
    """Push the intent before Buffer can see a create request."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return  # Standalone callers retain the marker in their local state file.
    if os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise RuntimeError("Buffer receipt persistence requires the main branch")
    repo = STATE.parents[1]
    commands = [
        ["git", "-c", "user.name=github-actions[bot]", "-c",
         "user.email=41898282+github-actions[bot]@users.noreply.github.com",
         "commit", "-m", "chore(food): record pending Buffer receipt", "--", str(STATE)],
        ["git", "push", "origin", "HEAD:refs/heads/main"],
    ]
    subprocess.run(["git", "add", "--", str(STATE)], cwd=repo, check=True)
    for command in commands:
        subprocess.run(command, cwd=repo, check=True)


def create_or_reconcile(key, channel, article):
    """Create once. If the receipt is lost, check Buffer before reporting failure."""
    mutation = """mutation($input: CreatePostInput!) {
      createPost(input:$input) {
        ... on PostActionSuccess {post{id text dueAt}}
        ... on MutationError {message}
      }
    }"""
    request = {"input": {
        "text": caption(article), "channelId": channel,
        "schedulingType": "automatic", "mode": "addToQueue",
        "metadata": {"facebook": {"type": "post"}},
    }}
    try:
        result = graphql(key, mutation, request).get("createPost") or {}
        post = result.get("post") or {}
        if post.get("id"):
            return post, "queued_one"
    except (OSError, RuntimeError, ValueError):
        # A transport failure can happen after Buffer commits the createPost.
        pass
    return reconcile_receipt(key, channel, article["url"]), "reconciled_one"


def recheck_before_create(key, channel, url):
    """Refresh provider state after the live page check and durable intent push.

    Return an existing receipt or a definitive no-create hold. Read failures
    propagate, preserving the pending marker for conservative reconciliation.
    """
    ensure_channel(key, channel)
    scheduled = recent_posts(key, channel, "scheduled")
    sent = recent_posts(key, channel, "sent")
    unresolved = recent_posts(key, channel, "draft, needs_approval, sending, error")
    matches = [p for p in scheduled + sent if url in buffer_article_urls([p])]
    if len(matches) > 1:
        raise RuntimeError("BUFFER_PRECREATE_MULTIPLE_MATCHES: reconcile IDs; no create attempted")
    if url in buffer_article_urls(unresolved):
        return None, "hold_existing_review"
    if matches:
        return matches[0], "reconciled_one"
    if len(scheduled) >= 9:
        return None, "hold_queue_full"
    return None, None


def main():
    # Authorize only the current Food publisher after the verified cutover.
    policy_file = Path(__file__).resolve().parents[1] / "config" / "social_publishing_policy.json"
    policy = json.loads(policy_file.read_text(encoding="utf-8"))
    if policy.get("project") != "an-ngon-co-deal":
        raise RuntimeError("Wrong social publishing policy; no posts sent.")
    if (policy.get("activePublisher") != "github-buffer-direct"
            or not policy.get("otherPublishers", {}).get("github_buffer_direct", {}).get("mayPublish", False)):
        print("SAFE HOLD: Food publisher policy does not authorize GitHub Buffer queue.")
        report_queue_status("hold_publisher", "Policy blocks direct publishing")
        return
    # Defense in depth: enable only after the Zapier RSS publisher is manually switched OFF.
    # Never backfill old public feed entries during cutover.
    cutover_raw = policy.get("githubBufferCutoverUtc")
    if not cutover_raw:
        print("SAFE HOLD: no verified Zapier-off cutover timestamp; no posting.")
        report_queue_status("hold_cutover", "No verified cutover date")
        return
    cutover = dt.datetime.fromisoformat(cutover_raw.replace("Z", "+00:00"))
    if cutover.tzinfo is None:
        raise RuntimeError("Cutover timestamp must be UTC and timezone-aware")

    key = os.getenv("FOOD_BUFFER_API_KEY", "").strip()
    channel = (os.getenv("FOOD_BUFFER_CHANNEL_ID") or FOOD_CHANNEL_ID).strip()
    if channel != FOOD_CHANNEL_ID:
        raise RuntimeError("Food Buffer channel ID mismatch; no posts sent.")
    enabled = os.getenv("FOOD_BUFFER_AUTO_QUEUE", "").lower() == "true"
    if not (key and channel and enabled):
        print("SAFE MODE: missing credentials or enable flag; no Buffer posts created.")
        report_queue_status("hold_credentials", "Queue permission or configuration missing")
        return
    history = json.loads(STATE.read_text("utf-8")) if STATE.exists() else {}
    seen = set(history.get("queued_urls", []))
    if "pending_receipt_url" in history:
        pending = history["pending_receipt_url"]
        if not isinstance(pending, str) or not pending.startswith(SITE + "/bai-viet/"):
            raise RuntimeError("Invalid pending Buffer receipt URL")
        # An in-flight receipt can be settled even if the website feed is down.
        ensure_channel(key, channel)
        post = reconcile_receipt(key, channel, pending)
        seen.add(pending)
        save_state(seen)
        print("FOOD_BUFFER_RECONCILED_RECEIPT " + json.dumps({
            "postId": post["id"], "dueAt": post.get("dueAt"), "url": pending,
        }, ensure_ascii=False), flush=True)
        report_queue_status("reconciled_one", "Matching receipt confirmed from an earlier run")
        return

    req = urllib.request.Request(FEED, headers={"User-Agent": "FoodBufferBridge/1.0"})
    with urllib.request.urlopen(req, timeout=20) as res:
        raw = res.read(1600001)
    if len(raw) > 1600000:
        raise RuntimeError("RSS exceeds safe read limit; no posts created.")
    diagnostics = {}
    articles = read_feed(raw, diagnostics=diagnostics)
    diagnostics["publishedAfterCutover"] = sum(a["published"] > cutover for a in articles)
    diagnostics["atOrBeforeCutover"] = sum(a["published"] <= cutover for a in articles)
    print("FOOD_RSS_PARSE_AUDIT " + json.dumps(diagnostics, ensure_ascii=False), flush=True)
    print("Public approved RSS articles:", len(articles))
    ensure_channel(key, channel)
    scheduled = recent_posts(key, channel, "scheduled")
    if len(scheduled) >= 9:
        print("Buffer queue has at least 9 posts; skipping.")
        report_queue_status("hold_queue_full", "Safe queue cap reached")
        return
    sent = recent_posts(key, channel, "sent")
    # Draft, approval, in-flight and failed items must be resolved in place.
    # They are not receipts of successful scheduling/publication. Read them in
    # one paginated filter rather than issuing four independent history scans.
    unresolved = recent_posts(key, channel, "draft, needs_approval, sending, error")
    unresolved_urls = buffer_article_urls(unresolved)
    existing_urls = buffer_article_urls(scheduled + sent)
    outcome = "no_eligible_article"
    for article in articles:  # RSS feed is newest-first; post only AFTER verified Zapier-off cutoff
        if article["published"] <= cutover:
            continue
        url = article["url"]
        if url in seen:
            continue
        if url in existing_urls:
            seen.add(url)
            continue
        if url in unresolved_urls:
            outcome = "hold_existing_review"
            continue  # Do not recreate, auto-approve, retry or mark as sent.
        verify_public_article(url)  # Live HTTP/canonical/OG/noindex gate before Facebook queueing.
        save_state(seen, pending=url)
        persist_pending_receipt()
        post, outcome = recheck_before_create(key, channel, url)
        if outcome in ("hold_existing_review", "hold_queue_full"):
            # No create was attempted. Clear this run's intent locally; the
            # successful workflow persists the cleared state. Never mark seen.
            save_state(seen)
            report_queue_status(outcome, "Provider state changed before create; no replacement sent")
            return
        if post is None:
            post, outcome = create_or_reconcile(key, channel, article)
        receipt = ("FOOD_BUFFER_QUEUED_RECEIPT " if outcome == "queued_one"
                   else "FOOD_BUFFER_RECONCILED_RECEIPT ")
        print(receipt + json.dumps({
            "postId": post["id"], "dueAt": post.get("dueAt"), "url": url,
        }, ensure_ascii=False), flush=True)
        seen.add(url)
        break  # MAXIMUM ONE NEW POST PER RUN
    save_state(seen)
    print("Saved anti-duplicate state. No secrets stored.")
    report_queue_status(outcome, {
        "queued_one": "One approved article queued; Facebook publication not yet verified",
        "reconciled_one": "One matching Buffer post found after an uncertain create response",
        "no_eligible_article": "No new verified post-cutover article to enqueue",
        "hold_existing_review": "An existing draft, approval, sending or error item requires reconciliation; no replacement created",
    }[outcome])


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Bridge safely stopped:", exc, file=sys.stderr)
        sys.exit(1)

