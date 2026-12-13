"""Offline checks for exact-channel queued receipts; never contact Buffer."""
import importlib.util
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("queued_food_audit", ROOT / "scripts" / "food_anf07_buffer_live_dedupe_readonly.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class QueueEvidenceTest(unittest.TestCase):
    def row(self, **changes):
        return {"id": "exact-id", "channelId": audit.FOOD_CHANNEL_ID,
                "status": "scheduled", "dueAt": "2026-12-13T05:30:00Z", **changes}

    def test_exact_receipt_is_queued_and_caption_is_not_logged(self):
        url = "https://an-ngon-co-deal.bvthn-1903.chatgpt.site/bai-viet/banh-com-lam-qua/"
        def read(key, query):
            self.assertTrue(query.startswith("query { post("))
            self.assertNotIn("mutation", query)
            return {"post": self.row()}
        with patch.object(audit, "graphql", side_effect=read):
            result = audit.scheduled_evidence("OFFLINE_ONLY", audit.FOOD_CHANNEL_ID,
                [{"id": "exact-id", "text": "PRIVATE CAPTION " + url}])
        self.assertEqual(result[0]["status"], "scheduled")
        self.assertEqual(result[0]["articleUrls"], [url])
        self.assertNotIn("PRIVATE CAPTION", str(result))
        self.assertNotIn("facebookPermalink", result[0])

    def test_wrong_id_channel_status_and_bad_due_date_do_not_verify(self):
        for changes in ({"id": "another"}, {"channelId": "another"},
                        {"status": "sent"}, {"dueAt": None},
                        {"dueAt": "not-a-date"}, {"dueAt": "2026-12-13T05:30:00"}):
            with self.subTest(changes=changes), patch.object(audit, "graphql", return_value={"post": self.row(**changes)}):
                row = audit.scheduled_evidence("OFFLINE_ONLY", audit.FOOD_CHANNEL_ID, [{"id":"exact-id"}])[0]
                self.assertNotEqual(row["status"], "scheduled")
                self.assertIsNone(row["dueAt"])

    def test_api_error_is_unavailable_not_an_empty_queue(self):
        with patch.object(audit, "graphql", side_effect=RuntimeError("read denied")):
            result = audit.scheduled_evidence("OFFLINE_ONLY", audit.FOOD_CHANNEL_ID, [{"id":"exact-id"}])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "detail_unavailable")

    def test_read_cap_and_invalid_id(self):
        with patch.object(audit, "graphql", return_value={"post": self.row()}) as read:
            audit.scheduled_evidence("OFFLINE_ONLY", audit.FOOD_CHANNEL_ID, [{"id":"exact-id"}]*12)
            self.assertEqual(read.call_count, 10)
            audit.scheduled_evidence("OFFLINE_ONLY", audit.FOOD_CHANNEL_ID, [{"id":'bad"} mutation'}])
            self.assertEqual(read.call_count, 10)
