#!/usr/bin/env python3
"""ANF-07: live Buffer Food queue/history deduplication audit, strictly READ ONLY.
Uses same verified Buffer channel and paginated reader as the production
approved-RSS publisher; does not call createPost or any write mutation.
"""
import hashlib,json,os,re,urllib.request
from urllib.parse import parse_qs, urlsplit
from pathlib import Path
from datetime import datetime,timezone
from food_buffer_rss import FOOD_CHANNEL_ID,FEED,buffer_article_urls,ensure_channel,graphql,recent_posts,read_feed

def facebook_permalink(value):
    """Retain only supported public Facebook post links without tracking data."""
    if not isinstance(value, str):
        return None
    try:
        url = urlsplit(value)
    except ValueError:
        return None
    if url.scheme != "https" or url.netloc.lower() not in ("www.facebook.com", "facebook.com", "m.facebook.com"):
        return None
    path = url.path.rstrip("/")
    if re.fullmatch(r"/[A-Za-z0-9._-]+/posts/(?:[0-9]+|pfbid[A-Za-z0-9]+)", path):
        return "https://www.facebook.com" + path
    if re.fullmatch(r"/[0-9]+_[0-9]+", path):
        page_id, post_id = path.lstrip("/").split("_")
        return f"https://www.facebook.com/{page_id}/posts/{post_id}"
    if path in ("/story.php", "/permalink.php"):
        query = parse_qs(url.query)
        story = query.get("story_fbid", [])
        page = query.get("id", [])
        if len(story) == len(page) == 1 and re.fullmatch(r"(?:[0-9]+|pfbid[A-Za-z0-9]+)", story[0]) and re.fullmatch(r"[0-9]+", page[0]):
            return f"https://www.facebook.com{path}?story_fbid={story[0]}&id={page[0]}"
    return None


def publication_evidence(key, channel, articles, by_url):
    """Join only the latest approved canonical URLs to exact, unique sent post IDs."""
    evidence = []
    for article in sorted(articles, key=lambda row: row["published"], reverse=True)[:10]:
        url = article["url"]
        matches = by_url.get(url, [])
        if len(matches) != 1 or matches[0]["status"] != "sent":
            continue
        post_id = matches[0]["id"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", post_id):
            continue
        row = {"articleUrl": url, "bufferPostId": post_id, "status": "sent", "facebookPermalink": None}
        try:
            query = "query { post(input: {id: " + json.dumps(post_id) + "}) {id channelId status externalLink} }"
            post = graphql(key, query).get("post") or {}
        except RuntimeError:
            row["status"] = "post_detail_unavailable"
        else:
            if post.get("id") == post_id and post.get("channelId") == channel and post.get("status") == "sent":
                row["facebookPermalink"] = facebook_permalink(post.get("externalLink"))
            else:
                row["status"] = "post_detail_unverified"
        evidence.append(row)
    return evidence


def scheduled_evidence(key, channel, posts):
    """Re-read queued IDs without exposing captions or claiming publication."""
    evidence = []
    for item in posts[:10]:  # Bounded read; never mutate queue entries.
        post_id = item.get("id")
        if not isinstance(post_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", post_id):
            continue
        row = {"bufferPostId": post_id, "status": "detail_unverified",
               "dueAt": None, "articleUrls": sorted(buffer_article_urls([item]))}
        try:
            query = ("query { post(input: {id: " + json.dumps(post_id) +
                     "}) {id channelId status dueAt} }")
            post = graphql(key, query).get("post") or {}
            due = post.get("dueAt")
            parsed = datetime.fromisoformat(due.replace("Z", "+00:00")) if isinstance(due, str) else None
            if (post.get("id") == post_id and post.get("channelId") == channel
                    and post.get("status") == "scheduled" and parsed is not None
                    and parsed.tzinfo is not None):
                row.update({"status": "scheduled", "dueAt": due})
        except (RuntimeError, ValueError, TypeError):
            row["status"] = "detail_unavailable"
        evidence.append(row)
    return evidence


def daily_receipt_summary(key, channel, scheduled, sent, unresolved, now=None):
    """Bounded exact-channel detail read; dueAt never stands in for sentAt."""
    from zoneinfo import ZoneInfo
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("Audit time must include timezone")
    today = now.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    groups = {"scheduled": scheduled, "sent": sent, "unresolved": unresolved}
    selected = [(group, post) for group, posts in groups.items() for post in posts[:10]]
    report = {"checkedAt": now.isoformat(), "dateVN": str(today),
              "timezone": "Asia/Ho_Chi_Minh", "detailLimitPerGroup": 10,
              "scheduledTodayConfirmed": 0, "sentTodayWithPermalinkConfirmed": 0,
              "failedNowConfirmed": 0, "unverifiedDetailCount": 0,
              "scopeComplete": all(len(posts) <= 10 for posts in groups.values()),
              "receipts": [], "writes": 0}
    ids = [post.get("id") for _, post in selected]
    if (any(not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", value) for value in ids)
            or len(set(ids)) != len(ids)):
        report.update(scopeComplete=False, unverifiedDetailCount=len(selected), readStatus="INVALID_OR_REPEATED_IDS")
        return report
    if not selected:
        report["readStatus"] = "OK"
        return report
    fields = "id channelId status dueAt sentAt externalLink"
    query = "query { " + " ".join(
        "p" + str(i) + ": post(input: {id: " + json.dumps(post["id"]) + "}) { " + fields + " }"
        for i, (_, post) in enumerate(selected)) + " }"
    try:
        details = graphql(key, query)
    except RuntimeError:
        report.update(scopeComplete=False, unverifiedDetailCount=len(selected), readStatus="DETAIL_UNAVAILABLE")
        return report
    def aware(value):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else None
            return parsed if parsed is not None and parsed.tzinfo is not None else None
        except (TypeError, ValueError):
            return None
    verified_sent = {}
    for i, (group, item) in enumerate(selected):
        post = details.get("p" + str(i)) or {}
        accepted = {"scheduled": {"scheduled"}, "sent": {"sent"},
                    "unresolved": {"draft", "needs_approval", "sending", "error"}}
        row = {"bufferPostId": item["id"], "status": "CHUA_XAC_MINH",
               "dueAt": None, "sentAt": None, "facebookPermalink": None}
        if post.get("id") != item["id"] or post.get("channelId") != channel or post.get("status") not in accepted[group]:
            report["unverifiedDetailCount"] += 1
        else:
            status = post["status"]
            row["status"] = status
            due, actual = aware(post.get("dueAt")), aware(post.get("sentAt"))
            row["dueAt"] = due.isoformat() if due else None
            # A timestamp in the future cannot prove a publication already occurred.
            actual = actual if actual and actual <= now else None
            row["sentAt"] = actual.isoformat() if actual else None
            row["facebookPermalink"] = facebook_permalink(post.get("externalLink")) if status == "sent" else None
            if status == "scheduled" and due:
                report["scheduledTodayConfirmed"] += int(due.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date() == today)
            elif status == "sent" and actual and row["facebookPermalink"]:
                # Multiple Buffer IDs can describe the same Facebook post.
                # Preserve exact receipts but count the permalink only once.
                link = row["facebookPermalink"]
                previous = verified_sent.get(link)
                if previous is None:
                    verified_sent[link] = {"sent": actual, "ids": [item["id"]]}
                else:
                    previous["sent"] = min(previous["sent"], actual)
                    previous["ids"].append(item["id"])
            elif status == "error":
                report["failedNowConfirmed"] += 1
            elif status in {"sent", "scheduled"}:
                report["unverifiedDetailCount"] += 1
        report["receipts"].append(row)
    report["sentTodayWithPermalinkConfirmed"] = sum(
        value["sent"].astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date() == today
        for value in verified_sent.values())
    report["sentCountingUnit"] = "unique_normalized_facebook_permalink"
    report["duplicateSentPermalinkRefs"] = [
        {"facebookPermalink": link, "bufferPostIds": sorted(value["ids"])}
        for link, value in sorted(verified_sent.items()) if len(value["ids"]) > 1]
    report["scopeComplete"] &= report["unverifiedDetailCount"] == 0
    report["readStatus"] = "OK" if report["scopeComplete"] else "PARTIAL"
    report["note"] = "Confirmed counts are lower bounds when scopeComplete=false. Due time is not publication time; drafts/approval/sending are not failures. Sent without valid sentAt and Facebook permalink remains unverified. Repeated normalized permalinks count once using earliest verified sentAt; all Buffer IDs remain in receipts."
    return report


def normhash(text):
    t=" ".join(str(text or "").split()).casefold()
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]

def main():
    key=os.getenv("FOOD_BUFFER_API_KEY","").strip()
    channel=(os.getenv("FOOD_BUFFER_CHANNEL_ID") or FOOD_CHANNEL_ID).strip()
    if not key:raise RuntimeError("FOOD_BUFFER_KEY_MISSING")
    if channel!=FOOD_CHANNEL_ID:raise RuntimeError("WRONG_FOOD_CHANNEL_ID")
    ensure_channel(key,channel)
    scheduled=recent_posts(key,channel,"scheduled")
    sent=recent_posts(key,channel,"sent")
    unresolved=recent_posts(key,channel,"draft, needs_approval, sending, error")
    by_url={}
    by_hash={}
    missing_text_posts=0
    posts_without_food_canonical=0
    auditable_text_posts=0
    for status,entries in [("scheduled",scheduled),("sent",sent)]:
        for item in entries:
            id=str(item.get("id") or "")
            content=str(item.get("text") or "").strip()
            # Buffer may return no text for media-only or provider imported posts.
            # Empty strings MUST NOT hash as duplicate Facebook posts.
            if not content:
                missing_text_posts+=1
                continue
            auditable_text_posts+=1
            digest=normhash(content)
            by_hash.setdefault(digest,[]).append({"id":id,"status":status})
            links=sorted(buffer_article_urls([item]))
            if not links:posts_without_food_canonical+=1
            for url in links:
                by_url.setdefault(url,[]).append({"id":id,"status":status})
    duplicate_urls={u:v for u,v in by_url.items() if len(v)>1}
    duplicate_bodies={h:v for h,v in by_hash.items() if len(v)>1}
    req=urllib.request.Request(FEED,headers={"User-Agent":"Food-Buffer-ReadOnly-Dedupe-Audit/1"})
    with urllib.request.urlopen(req,timeout=20) as resp:
        articles=read_feed(resp.read(1600000))
    policy=json.loads((Path(__file__).resolve().parents[1]/"config"/"social_publishing_policy.json").read_text(encoding="utf-8"))
    cutover=datetime.fromisoformat(policy["githubBufferCutoverUtc"].replace("Z","+00:00"))
    approved_after_cutover=[a for a in articles if a["published"]>cutover]
    report={
        "dailyReceipts":daily_receipt_summary(key,channel,scheduled,sent,unresolved),
        "mode":"read_only","channelVerified":"AN NGON CO DEAL Facebook via Buffer exact channel",
        "scheduledCount":len(scheduled),"sentCount":len(sent),
        "scheduledEvidence":scheduled_evidence(key,channel,scheduled),
        "scheduledDetailLimit":10,
        "combinedUnresolvedHistoryPreflight":"PASS",
        "unresolvedCount":len(unresolved),
        "publicRssUrlsWithUnresolvedPosts":sorted(buffer_article_urls(unresolved) & {a["url"] for a in articles}),
        "publicApprovedRssCount":len(articles),
        "approvedNewRssAfterVerifiedCutoverCount":len(approved_after_cutover),
        "noNewApprovedPostCutoverInput":len(approved_after_cutover)==0,
        "postsWithAuditableText":auditable_text_posts,
        "postsWithNoTextReturnedByBufferApi":missing_text_posts,
        "postsWithTextButNoCanonicalLink":posts_without_food_canonical,
        "distinctFoodCanonicalLinksInBuffer":len(by_url),
        "publicationEvidence":publication_evidence(key,channel,approved_after_cutover,by_url),
        "duplicateCanonicalCount":len(duplicate_urls),
        "duplicateContentHashCount":len(duplicate_bodies),
        "duplicateCanonicalPostRefs":{u:[v["status"] for v in posts] for u,posts in duplicate_urls.items()},
        "duplicateBodyHashes":{h:[v["status"] for v in posts] for h,posts in duplicate_bodies.items()},
        "decision":("DUPLICATE_FOUND" if duplicate_urls or duplicate_bodies else "INCONCLUSIVE_INCOMPLETE_PROVIDER_TEXT" if missing_text_posts or posts_without_food_canonical else "NO_DUPLICATES_IN_RETURNED_TEXT"),
        "writes":0,"secretsExposed":False,
        "note":"Empty Buffer API text is not a duplicate. Unavailable text/content prevents full page-level dedupe proof; do not count ANF-07 100% without a real E2E retry."
    }
    Path("reports").mkdir(exist_ok=True)
    Path("reports/food-anf07-buffer-live-dedupe-readonly.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("ANF07_BUFFER_READONLY_AUDIT",json.dumps(report,ensure_ascii=False))
    if duplicate_urls or duplicate_bodies:
        raise RuntimeError("FOOD_BUFFER_DUPLICATE_QUEUED_OR_SENT")
if __name__=="__main__":
    main()
