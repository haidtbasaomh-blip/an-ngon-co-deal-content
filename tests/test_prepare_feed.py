"""Quality gates for the public staging feed."""
import json
import copy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_feed import SITE, check_article, clean_title, site_content_issues, site_source_issues, main

ROOT = Path(__file__).resolve().parents[1]


class TestEditorial(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "ready.json").read_text(encoding="utf-8"))

    def test_articles_unique_and_valid(self):
        self.assertEqual(self.data["site"], SITE)
        self.assertEqual(self.data["articleCount"], len(self.data["articles"]))
        keys = [check_article(a) for a in self.data["articles"]]
        self.assertEqual(len(keys), len(set(keys)))
        headings = [clean_title(a["title"]) for a in self.data["articles"]]
        self.assertEqual(len(headings), len(set(headings)))

    def test_no_affiliate_without_verified_tracking(self):
        self.assertTrue(all(not a.get("affiliateLinks") for a in self.data["articles"]))

    def test_no_publication_in_github_source(self):
        self.assertEqual("ready_for_site", self.data["status"])
        self.assertTrue(all(a["publicationStatus"] == "ready_for_site" for a in self.data["articles"]))

    def test_idempotent_offline_export(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "out"
            command = [sys.executable, str(ROOT / "scripts" / "prepare_feed.py"),
                       "--input", str(ROOT / "ready.json"), "--output", str(out),
                       "--offline"]
            subprocess.run(command, check=True, capture_output=True)
            first = {p.relative_to(out): p.read_bytes() for p in out.rglob("*.json")}
            subprocess.run(command, check=True, capture_output=True)
            second = {p.relative_to(out): p.read_bytes() for p in out.rglob("*.json")}
            self.assertEqual(first, second)
            self.assertEqual(37, json.loads((out / "manifest.json").read_text())["countReady"])
            handoff = json.loads((out / "site_import_candidate.json").read_text())
            self.assertEqual(handoff["articleCount"], 0)
            self.assertFalse(handoff["liveInventoryVerified"])
            self.assertFalse(handoff["sitePublicationConfirmed"])
            self.assertFalse(handoff["autoPublish"])


class TestSiteContentHandoff(unittest.TestCase):
    def setUp(self):
        self.source = json.loads((ROOT / "ready.json").read_text(encoding="utf-8"))
        self.base = copy.deepcopy(next(a for a in self.source["articles"]
                                      if a["id"] == "bun-bo-nam-bo-ha-noi"))

    def export(self, articles, live=None, error=None):
        source = dict(self.source, articleCount=len(articles), articles=articles)
        before = copy.deepcopy(source)
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "source.json"
            out = Path(d) / "out"
            src.write_text(json.dumps(source, ensure_ascii=False), encoding="utf-8")
            source_bytes = src.read_bytes()
            with patch("sys.argv", ["prepare_feed.py", "--input", str(src), "--output", str(out)]), \
                    patch("prepare_feed.read_live", return_value=(live, error)):
                main()
            candidate = json.loads((out / "site_import_candidate.json").read_text())
            manifest = json.loads((out / "manifest.json").read_text())
            staged = json.loads((out / "ready.json").read_text())
            self.assertEqual(source_bytes, src.read_bytes())
            self.assertEqual(before["articles"], staged["articles"])
            self.assertFalse(candidate["autoPublish"])
            self.assertFalse(candidate["sitePublicationConfirmed"])
            self.assertFalse(candidate["completeSiteEligibilityVerified"])
            return candidate, manifest

    def test_existing_approved_articles_report_exact_site_hold(self):
        held = {a["id"]: site_content_issues(a) for a in self.source["articles"]
                if site_content_issues(a)}
        self.assertEqual(held, {"bun-ngan": ["template_unverified"],
                                "banh-gai-lam-qua": ["template_unverified"]})

    def test_body_intro_case_and_template_flag_match_site_hold(self):
        for field, value in [("body", "BẢN NHÁP"), ("intro", "Cần biên tập"),
                             ("body", "khung làm việc"), ("intro", "chưa kiểm chứng")]:
            with self.subTest(field=field, value=value):
                article = dict(self.base, **{field: value})
                self.assertEqual(site_content_issues(article), ["template_unverified"])
        self.assertEqual(site_content_issues(dict(self.base, templateBased=True)),
                         ["template_unverified"])

    def test_cautious_prose_remains_held_without_editing_or_revoking_approval(self):
        held = copy.deepcopy(self.base)
        held["body"] += " Không dựa vào câu chuyện chưa kiểm chứng."
        candidate, manifest = self.export([held], live=[])
        self.assertEqual(candidate["articleCount"], 0)
        self.assertEqual(candidate["heldForPhotoOrSourceReview"], 0)
        self.assertEqual(candidate["heldForSiteContentReview"], 1)
        self.assertEqual(candidate["heldTotal"], 1)
        self.assertEqual(manifest["siteContentHolds"],
                         [{"id": held["id"], "reasons": ["template_unverified"]}])
        self.assertTrue(held["approved"])
        self.assertEqual(held["editorialStatus"], "approved")

    def test_held_first_article_does_not_block_valid_next_candidate(self):
        held = copy.deepcopy(self.base)
        held.update(id="held-content-test", title="Bài kiểm thử còn chốt nội dung")
        held["body"] += " Bản nháp."
        candidate, _ = self.export([held, self.base], live=[])
        self.assertEqual([a["id"] for a in candidate["articles"]], [self.base["id"]])
        self.assertEqual(candidate["eligibleStagingCount"], 1)

    def test_content_and_photo_holds_overlap_without_double_counting_total(self):
        held = copy.deepcopy(self.base)
        held.update(templateBased=True, imageType="editorial_svg")
        candidate, _ = self.export([held], live=[])
        self.assertEqual(candidate["heldForPhotoOrSourceReview"], 1)
        self.assertEqual(candidate["heldForSiteContentReview"], 1)
        self.assertEqual(candidate["heldTotal"], 1)

    def test_unavailable_live_inventory_still_releases_no_candidate(self):
        candidate, _ = self.export([self.base], live=None, error="unavailable")
        self.assertEqual(candidate["eligibleStagingCount"], 1)
        self.assertEqual(candidate["articleCount"], 0)
        self.assertFalse(candidate["liveInventoryVerified"])

    def test_no_false_claim_of_full_site_eligibility(self):
        candidate, manifest = self.export([self.base], live=[])
        self.assertEqual(candidate["articleCount"], 1)
        self.assertEqual(manifest["siteContentCheckScope"], "template_unverified_only")
        self.assertFalse(manifest["completeSiteEligibilityVerified"])

    def test_unapproved_content_still_rejected(self):
        unapproved = dict(self.base, approved=False)
        with self.assertRaisesRegex(ValueError, "Not editorially approved"):
            check_article(unapproved)


class TestSiteSourceHandoff(unittest.TestCase):
    setUp = TestSiteContentHandoff.setUp
    export = TestSiteContentHandoff.export

    def test_known_approved_official_source_stays_held_by_current_site_policy(self):
        article = next(a for a in self.source["articles"]
                       if a["id"] == "cha-muc-ha-long-lam-qua")
        self.assertTrue(article["approved"])
        self.assertTrue(article["sourceReview"]["verified"])
        self.assertEqual(site_source_issues(article), ["source_domain_needs_review"])
        candidate, manifest = self.export([article], live=[])
        self.assertEqual(candidate["articleCount"], 0)
        self.assertEqual(candidate["heldForPhotoOrSourceReview"], 0)
        self.assertEqual(candidate["heldForSiteSourceReview"], 1)
        self.assertEqual(candidate["heldTotal"], 1)
        self.assertEqual(manifest["siteSourceHolds"],
                         [{"id": article["id"], "reasons": ["source_domain_needs_review"]}])

    def test_current_allowed_domains_subdomains_and_default_https_port(self):
        for source in ["https://vietnam.travel/", "https://beta-v2.vietnam.travel/vi/",
                       "https://csdl.vietnamtourism.gov.vn/shop/?item=656",
                       "https://vietnamtourism.vn/", "https://cafegiang.vn/",
                       "https://guide.michelin.com/vn/", "https://hanoi.gov.vn/",
                       "HTTPS://VIETNAM.TRAVEL:443/test"]:
            with self.subTest(source=source):
                self.assertEqual(site_source_issues(dict(self.base, source=source)), [])

    def test_spoofed_domains_credentials_ports_and_invalid_urls_stay_held(self):
        for source in ["https://vietnam.travel.evil.example/", "https://evilvietnam.travel/",
                       "https://vietnam.travel@evil.example/", "http://vietnam.travel/",
                       "https://user:pass@vietnam.travel/", "https://vietnam.travel:8443/",
                       "https://vietnam.travel:notaport/", "//vietnam.travel/", "not a url"]:
            with self.subTest(source=source):
                self.assertEqual(site_source_issues(dict(self.base, source=source)),
                                 ["source_domain_needs_review"])

    def test_missing_source_is_reported_separately(self):
        self.assertEqual(site_source_issues(dict(self.base, source="")), ["missing_source"])

    def test_source_held_first_article_allows_valid_next_handoff(self):
        held = dict(self.base, id="source-hold-test", title="Bài kiểm thử nguồn chưa được mở")
        held["source"] = "https://dulich.quangninh.gov.vn/Trang/ChiTietTinTuc.aspx?nid=2037"
        candidate, _ = self.export([held, self.base], live=[])
        self.assertEqual([a["id"] for a in candidate["articles"]], [self.base["id"]])
        self.assertEqual(candidate["eligibleStagingCount"], 1)

    def test_all_three_holds_count_one_article_and_do_not_rewrite_approval(self):
        held = dict(self.base, source="https://example.org/", templateBased=True,
                    imageType="editorial_svg")
        candidate, _ = self.export([held], live=[])
        self.assertEqual(candidate["heldForPhotoOrSourceReview"], 1)
        self.assertEqual(candidate["heldForSiteContentReview"], 1)
        self.assertEqual(candidate["heldForSiteSourceReview"], 1)
        self.assertEqual(candidate["heldTotal"], 1)

    def test_preflight_cannot_claim_live_evidence_or_full_eligibility(self):
        candidate, manifest = self.export([self.base], live=[])
        self.assertEqual(candidate["articleCount"], 1)
        self.assertEqual(manifest["siteSourceCheckScope"], "source_domain_only")
        self.assertFalse(manifest["completeSiteEligibilityVerified"])


if __name__ == "__main__":
    unittest.main()
