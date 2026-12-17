"""Offline daily receipt tests: dates, exact identity, partial reads, no publishing."""
import importlib.util
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("daily_food_audit", ROOT / "scripts/food_anf07_buffer_live_dedupe_readonly.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class DailyReceiptsTest(unittest.TestCase):
    now = datetime(2026, 12, 13, 5, 20, tzinfo=timezone.utc)
    def detail(self, id="p1", **changes):
        return {"id": id, "channelId": audit.FOOD_CHANNEL_ID, "status": "sent",
                "dueAt": "2026-12-13T05:30:00Z", "sentAt": "2026-12-12T17:00:00Z",
                "externalLink": "https://www.facebook.com/123/posts/456", **changes}
    def run_read(self, details, scheduled=None, sent=None, unresolved=None):
        with patch.object(audit, "graphql", return_value=details) as read:
            result = audit.daily_receipt_summary("OFFLINE", audit.FOOD_CHANNEL_ID,
                scheduled or [], sent or [], unresolved or [], now=self.now)
            if read.called:
                q = read.call_args.args[1]
                self.assertTrue(q.startswith("query { "))
                self.assertNotIn("mutation", q)
                self.assertNotIn("text", q)
                self.assertIn("sentAt", q)
            return result

    def test_vietnam_midnight_uses_sent_time_not_due_time(self):
        for actual, expected in [("2026-12-12T16:59:59Z", 0), ("2026-12-12T17:00:00Z", 1),
                                 ("2026-12-13T00:00:00+07:00", 1)]:
            with self.subTest(actual=actual):
                r = self.run_read({"p0": self.detail(sentAt=actual)}, sent=[{"id":"p1"}])
                self.assertEqual(r["sentTodayWithPermalinkConfirmed"], expected)
                self.assertTrue(r["scopeComplete"])

    def test_due_only_future_naive_or_missing_permalink_never_proves_sent(self):
        for changes in [{"sentAt":None}, {"sentAt":"2026-12-13T05:21:00Z"},
                        {"sentAt":"2026-12-13T05:00:00"}, {"sentAt":"invalid"},
                        {"externalLink":None}, {"externalLink":"https://evil.example/posts/456"}]:
            with self.subTest(changes=changes):
                r = self.run_read({"p0": self.detail(**changes)}, sent=[{"id":"p1"}])
                self.assertEqual(r["sentTodayWithPermalinkConfirmed"], 0)
                self.assertEqual(r["unverifiedDetailCount"], 1)
                self.assertFalse(r["scopeComplete"])

    def test_wrong_channel_id_or_status_is_unknown(self):
        for changes in [{"id":"other"}, {"channelId":"other"}, {"status":"scheduled"}]:
            r = self.run_read({"p0": self.detail(**changes)}, sent=[{"id":"p1"}])
            self.assertEqual(r["receipts"][0]["status"], "CHUA_XAC_MINH")
            self.assertFalse(r["scopeComplete"])

    def test_queue_today_is_not_published(self):
        r = self.run_read({"p0": self.detail(status="scheduled", sentAt=None)}, scheduled=[{"id":"p1"}])
        self.assertEqual(r["scheduledTodayConfirmed"], 1)
        self.assertEqual(r["sentTodayWithPermalinkConfirmed"], 0)

    def test_drafts_approval_and_sending_are_not_errors(self):
        for status in ["draft", "needs_approval", "sending", "error"]:
            r = self.run_read({"p0":self.detail(status=status)}, unresolved=[{"id":"p1"}])
            self.assertEqual(r["failedNowConfirmed"], int(status=="error"))

    def test_detail_cap_is_explicit_and_single_batched_query(self):
        posts=[{"id":"p"+str(i)} for i in range(11)]
        details={"p"+str(i):self.detail(id="p"+str(i),externalLink="https://facebook.com/123/posts/"+str(100+i)) for i in range(10)}
        r=self.run_read(details,sent=posts)
        self.assertEqual(len(r["receipts"]),10)
        self.assertFalse(r["scopeComplete"])
        self.assertEqual(r["sentTodayWithPermalinkConfirmed"],10)

    def test_api_error_and_missing_details_are_unknown(self):
        with patch.object(audit,"graphql",side_effect=RuntimeError("denied")):
            r=audit.daily_receipt_summary("OFFLINE",audit.FOOD_CHANNEL_ID,[],[{"id":"p1"}],[],now=self.now)
        self.assertEqual(r["readStatus"],"DETAIL_UNAVAILABLE")
        self.assertFalse(r["scopeComplete"])
        r=self.run_read({},sent=[{"id":"p1"}])
        self.assertFalse(r["scopeComplete"])

    def test_naive_audit_clock_is_rejected_before_provider_read(self):
        with patch.object(audit, "graphql") as read, self.assertRaises(ValueError):
            audit.daily_receipt_summary("OFFLINE", audit.FOOD_CHANNEL_ID, [], [], [],
                now=datetime(2026, 12, 13, 5, 20))
        read.assert_not_called()

    def test_duplicate_or_invalid_id_makes_no_query(self):
        for posts in [[{"id":"p1"},{"id":"p1"}],[{"id":'bad"} mutation'}]]:
            with patch.object(audit,"graphql") as read:
                r=audit.daily_receipt_summary("OFFLINE",audit.FOOD_CHANNEL_ID,[],posts,[],now=self.now)
            read.assert_not_called()
            self.assertFalse(r["scopeComplete"])


    def test_duplicate_permalink_counts_once_and_preserves_ids(self):
        details={"p0":self.detail(id="a"),
                 "p1":self.detail(id="b",externalLink="https://m.facebook.com/123/posts/456?tracking=1")}
        result=self.run_read(details,sent=[{"id":"a"},{"id":"b"}])
        self.assertEqual(result["sentTodayWithPermalinkConfirmed"],1)
        self.assertEqual(len(result["receipts"]),2)
        self.assertEqual(result["duplicateSentPermalinkRefs"][0]["bufferPostIds"],["a","b"])
        self.assertTrue(result["scopeComplete"])

    def test_duplicate_old_permalink_is_not_new_publication_today(self):
        result=self.run_read({"p0":self.detail(id="a"),
            "p1":self.detail(id="b",sentAt="2026-12-12T16:59:59Z")},
            sent=[{"id":"a"},{"id":"b"}])
        self.assertEqual(result["sentTodayWithPermalinkConfirmed"],0)

    def test_distinct_permalinks_count_as_distinct_publications(self):
        result=self.run_read({"p0":self.detail(id="a"),
            "p1":self.detail(id="b",externalLink="https://facebook.com/123/posts/789")},
            sent=[{"id":"a"},{"id":"b"}])
        self.assertEqual(result["sentTodayWithPermalinkConfirmed"],2)
        self.assertEqual(result["duplicateSentPermalinkRefs"],[])

if __name__ == "__main__":
    unittest.main()
