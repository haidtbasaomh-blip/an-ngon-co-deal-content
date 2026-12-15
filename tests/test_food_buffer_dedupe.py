"""BF-07: offline replay tests for the production Food RSS -> Buffer bridge.
All feed and Buffer API responses are mocked. Never performs network calls or posts.
"""
from email.message import Message
import datetime as dt
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts" / "food_buffer_rss.py"
spec = importlib.util.spec_from_file_location("food_buffer_rss_under_test", SOURCE)
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)

URL = "https://an-ngon-co-deal.bvthn-1903.chatgpt.site/bai-viet/test-after-cutover-20261117/"

def fixture(pub_date="Tue, 17 Nov 2026 14:00:00 GMT"):
    return ("""<?xml version="1.0"?>
<rss version="2.0"><channel><item>
<title>Bai viet am thuc moi da phe duyet</title>
<link>""" + URL + """</link>
<description>Thong tin am thuc thuc te, noi dung goc duoc kiem tra.</description>
<pubDate>""" + pub_date + """</pubDate>
</item></channel></rss>""").encode("utf-8")

class PageResponse(io.BytesIO):
    def __init__(self, data, url=URL, status=200, robots=()):
        super().__init__(data)
        self.status, self.url = status, url
        self.headers = Message()
        for value in robots:
            self.headers['X-Robots-Tag'] = value
    def geturl(self):
        return self.url

class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "buffer_food_seen.json"
        self.posts = []
        self.sent_posts = []
        self.other_posts = []
        self.bad_pagination = False
        self.create_calls = 0
        self.create_response = "normal"
        self.feed = fixture()
        self.page_mode = "ok"
        self.page_reads = 0
        self.stack = [
            patch.object(bridge, "STATE", self.path),
            patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
            patch.object(bridge.urllib.request, "urlopen", side_effect=self.feed_response),
            patch.object(bridge, "open_public_article", side_effect=self.feed_response),
            patch.object(bridge, "graphql", side_effect=self.api),
            patch.dict(os.environ, {"FOOD_BUFFER_API_KEY": "OFFLINE_TEST_ONLY",
                                    "FOOD_BUFFER_CHANNEL_ID": bridge.FOOD_CHANNEL_ID,
                                    "FOOD_BUFFER_AUTO_QUEUE": "true"}),
        ]
        for patcher in self.stack:
            patcher.start()
            self.addCleanup(patcher.stop)

    def feed_response(self, req, timeout=20):
        if req.full_url == bridge.FEED:
            return io.BytesIO(self.feed)
        self.assertEqual(req.full_url, URL, "Unexpected page fetch or cross-site request")
        self.page_reads += 1
        if self.page_mode == "http404":
            raise bridge.urllib.error.HTTPError(req.full_url, 404, "Not found", {}, None)
        canonical = URL if self.page_mode != "wrong_canonical" else URL + "other/"
        robots = "noindex,nofollow" if self.page_mode == "noindex" else "index,follow"
        if self.page_mode == "none":
            robots = "none"
        og = "" if self.page_mode == "missing_og" else '<meta property="og:title" content="Bai viet da duyet">'
        markup = (f'<html><head><link rel="canonical" href="{canonical}">'
                  f'<meta name="robots" content="{robots}">{og}</head><body>OK</body></html>')
        if self.page_mode == "duplicate_canonical":
            markup = markup.replace('<head>', '<head><link rel="canonical" href="https://example.invalid/">')
        return PageResponse(markup.encode("utf-8"))

    def api(self, key, query, variables=None):
        self.assertEqual(key, "OFFLINE_TEST_ONLY")
        if "account { organizations" in query:
            return {"account": {"organizations": [{"id": "org-test"}]}}
        if "channels(input:" in query:
            return {"channels": [{"id": bridge.FOOD_CHANNEL_ID,
                                  "service": "facebook", "name": "Ăn Ngon Có Deal"}]}
        if "posts(first:" in query:
            if "status: [scheduled]" in query:
                return {"posts": {"edges": [{"node": p} for p in self.posts],
                                  "pageInfo": {"hasNextPage": False, "endCursor": None}}}
            if "status: [sent]" in query:
                second = 'after: "sent-page-2"' in query
                items = self.sent_posts[100:] if second else self.sent_posts[:100]
                more = not second and len(self.sent_posts) > 100
                cursor = "sent-page-2" if more else None
                if self.bad_pagination:
                    more, cursor = True, None
                return {"posts": {"edges": [{"node": p} for p in items],
                                  "pageInfo": {"hasNextPage": more, "endCursor": cursor}}}
            if "status: [draft, needs_approval, sending, error]" in query:
                return {"posts": {"edges": [{"node": p} for p in self.other_posts],
                                  "pageInfo": {"hasNextPage": False, "endCursor": None}}}
            self.fail("Unexpected Buffer post filter")
        if "createPost" in query:
            self.create_calls += 1
            self.assertEqual(variables["input"]["metadata"], {"facebook": {"type": "post"}})
            item = {"id": "offline-test-post-1", "text": variables["input"]["text"]}
            if self.create_response == "timeout_before_acceptance":
                raise TimeoutError("offline timeout")
            self.posts.append(item)
            if self.create_response == "timeout_after_acceptance":
                raise TimeoutError("offline timeout")
            if self.create_response == "timeout_after_multiple_matches":
                self.posts.append({**item, "id": "offline-test-post-2"})
                raise TimeoutError("offline timeout")
            return {"createPost": {"post": item}}
        self.fail("Unexpected GraphQL query: " + query[:90])

    def test_replay_same_canonical_does_not_create_second_queue_post(self):
        bridge.main()
        self.assertEqual(self.create_calls, 1)
        self.assertEqual(json.loads(self.path.read_text())["queued_urls"], [URL])
        bridge.main()
        self.assertEqual(self.create_calls, 1, "Second run duplicated a post")
        self.assertEqual(len(self.posts), 1)

    def test_public_page_is_checked_before_first_buffer_post(self):
        bridge.main()
        self.assertEqual(self.page_reads, 1)
        self.assertEqual(self.create_calls, 1)

    def test_lost_create_receipt_reconciles_same_post_and_replay(self):
        self.create_response = "timeout_after_acceptance"
        with patch.object(bridge, "report_queue_status") as status:
            bridge.main()
        self.assertEqual(status.call_args.args[0], "reconciled_one")
        self.assertEqual(json.loads(self.path.read_text())["queued_urls"], [URL])
        bridge.main()
        self.assertEqual(self.create_calls, 1)

    def test_timeout_without_visible_post_does_not_retry_create(self):
        self.create_response = "timeout_before_acceptance"
        with self.assertRaisesRegex(RuntimeError, "matching post IDs=0"):
            bridge.main()
        self.assertEqual(self.create_calls, 1)
        self.assertEqual(json.loads(self.path.read_text())["pending_receipt_url"], URL)
        with self.assertRaisesRegex(RuntimeError, "matching post IDs=0"):
            bridge.main()
        self.assertEqual(self.create_calls, 1, "Replay sent another create")

    def test_multiple_matching_posts_do_not_count_as_reconciled(self):
        self.create_response = "timeout_after_multiple_matches"
        with self.assertRaisesRegex(RuntimeError, "matching post IDs=2"):
            bridge.main()
        self.assertEqual(self.create_calls, 1)
        self.assertEqual(json.loads(self.path.read_text())["pending_receipt_url"], URL)

    def test_delayed_receipt_is_reconciled_on_next_run(self):
        self.create_response = "timeout_before_acceptance"
        with self.assertRaisesRegex(RuntimeError, "matching post IDs=0"):
            bridge.main()
        self.sent_posts.append({"id": "late", "text": URL})
        bridge.main()
        self.assertEqual(self.create_calls, 1)
        self.assertEqual(json.loads(self.path.read_text())["queued_urls"], [URL])
        self.assertNotIn("pending_receipt_url", json.loads(self.path.read_text()))

    def test_pending_receipt_is_reconciled_without_the_rss_feed(self):
        bridge.save_state(set(), pending=URL)
        self.sent_posts.append({"id": "late", "text": URL})
        with patch.object(bridge.urllib.request, "urlopen", side_effect=OSError("RSS unavailable")) as read:
            bridge.main()
        read.assert_not_called()
        self.assertEqual(self.create_calls, 0)
        self.assertEqual(json.loads(self.path.read_text())["queued_urls"], [URL])
        self.assertNotIn("pending_receipt_url", json.loads(self.path.read_text()))

    def test_pending_receipt_is_retained_when_buffer_has_no_match(self):
        bridge.save_state(set(), pending=URL)
        with patch.object(bridge.urllib.request, "urlopen", side_effect=OSError("RSS unavailable")) as read:
            with self.assertRaisesRegex(RuntimeError, "matching post IDs=0"):
                bridge.main()
        read.assert_not_called()
        self.assertEqual(self.create_calls, 0)
        self.assertEqual(json.loads(self.path.read_text())["pending_receipt_url"], URL)

    def test_failed_intent_push_does_not_call_buffer_create(self):
        with patch.object(bridge, "persist_pending_receipt", side_effect=OSError("push rejected")):
            with self.assertRaisesRegex(OSError, "push rejected"):
                bridge.main()
        self.assertEqual(self.create_calls, 0)

    def test_post_appears_during_intent_push_reconciles_without_create(self):
        with patch.object(bridge, "persist_pending_receipt", side_effect=lambda: self.posts.append({"id":"appeared", "text":URL})):
            with patch.object(bridge,"report_queue_status") as status:
                bridge.main()
        self.assertEqual(self.create_calls,0)
        self.assertEqual(status.call_args.args[0],"reconciled_one")
        state=json.loads(self.path.read_text())
        self.assertEqual(state["queued_urls"],[URL])
        self.assertNotIn("pending_receipt_url",state)

    def test_queue_fills_during_intent_push_clears_own_unsubmitted_intent(self):
        def fill():
            self.posts.extend({"id":f"new-{i}","text":"Unrelated"} for i in range(9))
        with patch.object(bridge,"persist_pending_receipt",side_effect=fill), patch.object(bridge,"report_queue_status") as status:
            bridge.main()
        self.assertEqual(self.create_calls,0)
        self.assertEqual(status.call_args.args[0],"hold_queue_full")
        state=json.loads(self.path.read_text())
        self.assertNotIn("pending_receipt_url",state)
        self.assertNotIn(URL,state["queued_urls"])

    def test_unresolved_appears_during_intent_push_not_marked_seen(self):
        for kind in ("draft","needs_approval","sending","error"):
            with self.subTest(kind=kind):
                self.other_posts=[]
                if self.path.exists(): self.path.unlink()
                with patch.object(bridge,"persist_pending_receipt",side_effect=lambda: self.other_posts.append({"id":"held", "text":URL})), patch.object(bridge,"report_queue_status") as status:
                    bridge.main()
                self.assertEqual(self.create_calls,0)
                self.assertEqual(status.call_args.args[0],"hold_existing_review")
                state=json.loads(self.path.read_text())
                self.assertNotIn(URL,state["queued_urls"])
                self.assertNotIn("pending_receipt_url",state)

    def test_multiple_posts_appear_after_intent_keeps_marker_no_create(self):
        def duplicates():
            self.posts.extend({"id":f"duplicate-{i}","text":URL} for i in range(2))
        with patch.object(bridge,"persist_pending_receipt",side_effect=duplicates), self.assertRaisesRegex(RuntimeError,"PRECREATE_MULTIPLE_MATCHES"):
            bridge.main()
        self.assertEqual(self.create_calls,0)
        self.assertEqual(json.loads(self.path.read_text())["pending_receipt_url"],URL)

    def test_recheck_read_failure_keeps_marker_no_create(self):
        def fail_recheck():
            self.bad_pagination=True
        with patch.object(bridge,"persist_pending_receipt",side_effect=fail_recheck), self.assertRaisesRegex(RuntimeError,"cursor"):
            bridge.main()
        self.assertEqual(self.create_calls,0)
        self.assertEqual(json.loads(self.path.read_text())["pending_receipt_url"],URL)

    def test_recheck_wrong_channel_stops_before_create(self):
        with patch.object(bridge,"ensure_channel",side_effect=[None,RuntimeError("Wrong Fanpage")]), self.assertRaisesRegex(RuntimeError,"Wrong Fanpage"):
            bridge.main()
        self.assertEqual(self.create_calls,0)
        self.assertEqual(json.loads(self.path.read_text())["pending_receipt_url"],URL)

    def test_noindex_or_wrong_canonical_or_missing_og_fails_closed(self):
        for mode in ("noindex", "none", "duplicate_canonical", "wrong_canonical", "missing_og"):
            with self.subTest(mode=mode):
                self.page_mode = mode
                with self.assertRaisesRegex(RuntimeError, "canonical/indexable OG"):
                    bridge.main()
                self.assertEqual(self.create_calls, 0)
                self.assertFalse(self.path.exists())

    def test_live_article_http_404_does_not_queue(self):
        self.page_mode = "http404"
        with self.assertRaises(bridge.urllib.error.HTTPError):
            bridge.main()
        self.assertEqual(self.create_calls, 0)

    def test_lost_ledger_still_dedupes_from_buffer_queue(self):
        bridge.main()
        self.assertEqual(self.create_calls, 1)
        self.path.unlink()
        bridge.main()
        self.assertEqual(self.create_calls, 1, "Missing ledger caused replay")
        self.assertEqual(json.loads(self.path.read_text())["queued_urls"], [URL])

    def test_old_article_is_not_backfilled_after_cutover(self):
        self.feed = fixture("Tue, 17 Nov 2026 13:00:00 GMT")
        bridge.main()
        self.assertEqual(self.create_calls, 0)
        self.assertEqual(json.loads(self.path.read_text())["queued_urls"], [])

    def test_wrong_channel_id_fails_closed(self):
        os.environ["FOOD_BUFFER_CHANNEL_ID"] = "INVALID-CHANNEL"
        with self.assertRaisesRegex(RuntimeError, "channel ID mismatch"):
            bridge.main()
        self.assertEqual(self.create_calls, 0)

    def test_sent_tracking_url_without_trailing_slash_is_not_reposted(self):
        self.sent_posts = [{"id": "already-sent", "text": (
            "Đã gửi: (" + URL.rstrip("/") + "?utm_source=facebook#bai-viet)."
        )}]
        bridge.main()
        self.assertEqual(self.create_calls, 0)
        self.assertEqual(json.loads(self.path.read_text())["queued_urls"], [URL])

    def test_url_inside_an_external_link_does_not_mark_article_seen(self):
        self.sent_posts = [{"id": "different-site",
                            "text": "https://example.com/redirect?next=" + URL}]
        bridge.main()
        self.assertEqual(self.create_calls, 1)

    def test_sent_post_on_second_buffer_page_is_not_reposted(self):
        # Buffer limits reads to 100 posts/page. A link at position 101 must be detected.
        self.sent_posts = [{"id": "old-" + str(i), "text": "Unrelated old post"}
                           for i in range(100)]
        self.sent_posts.append({"id": "old-101", "text": "Previously sent: " + URL})
        bridge.main()
        self.assertEqual(self.create_calls, 0, "A previously sent article was queued again")
        self.assertEqual(json.loads(self.path.read_text())["queued_urls"], [URL])

    def test_missing_buffer_cursor_fails_closed_before_posting(self):
        self.bad_pagination = True
        self.sent_posts = [{"id": "old", "text": "Unrelated"}]
        with self.assertRaisesRegex(RuntimeError, "cursor"):
            bridge.main()
        self.assertEqual(self.create_calls, 0)

    def test_incomplete_scheduled_history_does_not_count_as_empty(self):
        last_page = {"hasNextPage": False, "endCursor": None}
        for history in (
            {"pageInfo": last_page},
            {"edges": [None], "pageInfo": last_page},
            {"edges": [{"node": None}], "pageInfo": last_page},
            {"edges": [{"node": {"text": URL}}], "pageInfo": last_page},
            {"edges": [{"node": {"id": "no-text-field"}}], "pageInfo": last_page},
        ):
            with self.subTest(history=history):
                def api(key, query, variables=None):
                    if "status: [scheduled]" in query:
                        return {"posts": history}
                    return self.api(key, query, variables)

                with patch.object(bridge, "graphql", side_effect=api):
                    with self.assertRaisesRegex(RuntimeError, "incomplete"):
                        bridge.main()
                self.assertEqual(self.create_calls, 0)
                self.assertFalse(self.path.exists())

    def test_repeated_id_on_second_sent_page_holds_before_create(self):
        self.sent_posts = [{"id": f"sent-{i}", "text": None} for i in range(100)]
        self.sent_posts.append(self.sent_posts[0].copy())
        with self.assertRaisesRegex(RuntimeError, "repeated a post ID"):
            bridge.main()
        self.assertEqual(self.create_calls, 0)
        self.assertFalse(self.path.exists())

    def test_pending_receipt_survives_incomplete_history_response(self):
        bridge.save_state(set(), pending=URL)
        before = self.path.read_bytes()

        def api(key, query, variables=None):
            if "status: [sent]" in query:
                return {"posts": {"pageInfo": {"hasNextPage": False}}}
            return self.api(key, query, variables)

        with patch.object(bridge, "graphql", side_effect=api):
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                bridge.main()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.create_calls, 0)

    def test_buffer_queue_near_free_limit_does_not_overfill(self):
        self.posts = [{"id": "pending-" + str(i), "text": "Another queued post"}
                      for i in range(9)]
        bridge.main()
        self.assertEqual(self.create_calls, 0)


    def test_unresolved_statuses_never_create_replacement_posts(self):
        for status_name in ("draft", "needs_approval", "sending", "error"):
            with self.subTest(status=status_name):
                self.other_posts = [{"id": "existing-" + status_name,
                                     "text": URL + "?utm_source=buffer"}]
                self.posts = []
                self.create_calls = 0
                if self.path.exists():
                    self.path.unlink()
                with patch.object(bridge, "report_queue_status") as result:
                    bridge.main()
                self.assertEqual(self.create_calls, 0, "Unresolved post was recreated")
                self.assertEqual(result.call_args.args[0], "hold_existing_review")
                self.assertNotIn(URL, json.loads(self.path.read_text())["queued_urls"],
                                 "Unresolved posts must not be marked scheduled/sent")

    def test_unrelated_unresolved_post_does_not_block_new_article(self):
        self.other_posts = [{"id": "unrelated-draft",
                             "text": bridge.SITE + "/bai-viet/another-article/"}]
        bridge.main()
        self.assertEqual(self.create_calls, 1)

    def test_incomplete_unresolved_history_holds_before_create(self):
        def api(key, query, variables=None):
            if "status: [draft, needs_approval, sending, error]" in query:
                return {"posts": {"pageInfo": {"hasNextPage": False}}}
            return self.api(key, query, variables)
        with patch.object(bridge, "graphql", side_effect=api):
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                bridge.main()
        self.assertEqual(self.create_calls, 0)
        self.assertFalse(self.path.exists())

    def test_unresolved_second_page_is_not_reposted(self):
        def api(key, query, variables=None):
            if "status: [draft, needs_approval, sending, error]" in query:
                if 'after: "held-next"' in query:
                    return {"posts": {"edges": [{"node": {"id": "held-101", "text": URL}}],
                                      "pageInfo": {"hasNextPage": False, "endCursor": None}}}
                return {"posts": {"edges": [{"node": {"id": f"held-{i}", "text": None}}
                                           for i in range(100)],
                                  "pageInfo": {"hasNextPage": True, "endCursor": "held-next"}}}
            return self.api(key, query, variables)
        with patch.object(bridge, "graphql", side_effect=api):
            bridge.main()
        self.assertEqual(self.create_calls, 0)
        self.assertNotIn(URL, json.loads(self.path.read_text())["queued_urls"])


class FeedParsingTest(unittest.TestCase):
    def test_reasons_account_for_every_feed_item(self):
        good = fixture().decode("utf-8").split("<item>",1)[1].split("</item>",1)[0]
        def item(slug, date, title=None, desc=None):
            u = bridge.SITE + "/bai-viet/" + slug
            return ("<item><title>" + (title or "Bai viet am thuc duoc kiem tra") +
                    "</title><link>" + u + "</link><description>" +
                    (desc or "Noi dung am thuc thuc te duoc kiem tra ky.") +
                    "</description><pubDate>" + date + "</pubDate></item>")
        date = "Tue, 17 Nov 2026 14:00:00 GMT"
        xml = ("<rss><channel><item>" + good + "</item>"
               + "<item>" + good + "</item>"
               + item("bad-date/", "not a timestamp")
               + item("missing-date/", "")
               + item("timezone-missing/", "Tue, 17 Nov 2026 14:00:00")
               + item("future/", "Fri, 17 Nov 2099 14:00:00 GMT")
               + item("wrong-path", date)
               + item("query/?p=1", date)
               + item("short-title/", date, title="ABC")
               + item("short-desc/", date, desc="ABC")
               + item("valid-second/", date) + "</channel></rss>")
        audit = {}
        found = bridge.read_feed(xml.encode(), audit, dt.datetime(2026,11,24,tzinfo=dt.timezone.utc))
        self.assertEqual(len(found), 2)
        self.assertEqual(audit["rssItems"], 11)
        self.assertEqual(audit["parsedEligibleArticles"], 2)
        self.assertEqual(audit["excludedCounts"], {
            "duplicate_url": 1, "invalid_pubdate": 1, "missing_pubdate": 1,
            "timezone_missing": 1, "future_pubdate": 1,
            "noncanonical_article_url": 2, "title_too_short": 1, "description_too_short": 1
        })
        self.assertEqual(sum(audit["excludedCounts"].values()), 9)

    def test_invalid_date_does_not_block_valid_new_article(self):
        xml = fixture("not-a-date").decode().replace(URL, bridge.SITE + "/bai-viet/bad-date/")
        xml = xml.replace("</channel>", fixture().decode().split("<channel>")[1].split("</channel>")[0] + "</channel>")
        found = bridge.read_feed(xml.encode(), now=dt.datetime(2026,11,24,tzinfo=dt.timezone.utc))
        self.assertEqual([a["url"] for a in found], [URL])


class PublicArticlePreflightTest(unittest.TestCase):
    def markup(self, robots="index,follow", canonical=None):
        canonical = canonical if canonical is not None else f'<link rel="canonical" href="{URL}">'
        return (f'<html><head>{canonical}<meta name="robots" content="{robots}">'
                '<meta property="og:title" content="Food article"></head><body>OK</body></html>').encode()

    def check(self, response):
        with patch.object(bridge, "open_public_article", return_value=response), patch.object(bridge, "graphql") as api:
            try:
                return bridge.verify_public_article(URL)
            finally:
                api.assert_not_called()

    def test_none_meta_rejected(self):
        for robots in ['none', 'NONE', 'index, none', 'noindex,follow']:
            with self.subTest(robots=robots), self.assertRaises(RuntimeError):
                self.check(PageResponse(self.markup(robots)))

    def test_all_header_instances_checked(self):
        for robots in [('index', 'none'), ('index', 'googlebot: none'), ('index', 'noindex')]:
            with self.subTest(robots=robots), self.assertRaises(RuntimeError):
                self.check(PageResponse(self.markup(), robots=robots))

    def test_duplicate_canonicals_rejected_in_both_orders(self):
        good=f'<link rel="canonical" href="{URL}">'
        wrong='<link rel="canonical" href="https://example.invalid/">'
        for tags in [wrong+good, good+wrong, good+good, '']:
            with self.subTest(tags=tags), self.assertRaises(RuntimeError):
                self.check(PageResponse(self.markup(canonical=tags)))

    def test_exact_200_and_final_url_required(self):
        for status, url in [(201, URL), (204, URL), (200, URL+'different/'), (200, 'https://example.invalid/')]:
            with self.subTest(status=status,url=url), self.assertRaises(RuntimeError):
                self.check(PageResponse(self.markup(),url=url,status=status))

    def test_oversized_response_rejected(self):
        with self.assertRaisesRegex(RuntimeError,'read limit'):
            self.check(PageResponse(self.markup()+b' ' * 500001))

    def test_noncanonical_input_makes_no_request(self):
        for url in [URL+'?x=1', bridge.SITE+'/bai-viet/../go/1/', 'https://example.invalid/']:
            with patch.object(bridge,'open_public_article') as read, self.assertRaises(RuntimeError):
                bridge.verify_public_article(url)
            read.assert_not_called()

    def test_redirect_handler_stops_before_requesting_target(self):
        for code in (301,302,303,307,308):
            with self.subTest(code=code), self.assertRaisesRegex(RuntimeError,'no redirect followed'):
                bridge.RejectArticleRedirects().redirect_request(None,None,code,'',{},'https://example.invalid/')

    def test_direct_article_and_image_preview_none_still_pass(self):
        self.assertTrue(self.check(PageResponse(self.markup('index, max-image-preview:none'))))
        self.assertTrue(self.check(PageResponse(self.markup(),robots=('max-image-preview:none',))))

    def test_opener_installs_redirect_blocker(self):
        with patch.object(bridge.urllib.request,'build_opener') as build:
            req=bridge.urllib.request.Request(URL)
            bridge.open_public_article(req)
            self.assertIsInstance(build.call_args.args[0],bridge.RejectArticleRedirects)
            build.return_value.open.assert_called_once_with(req,timeout=20)

if __name__ == "__main__":
    unittest.main()

