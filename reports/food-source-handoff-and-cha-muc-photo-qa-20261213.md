# Food: source-domain handoff preflight and Chả mực photo QA — 13/12/2026

## Result

[PR14](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/pull/14) merged as [ac3b92851eae018afab7cf59d7158cb4efd68940](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/commit/ac3b92851eae018afab7cf59d7158cb4efd68940). The exporter now reports and excludes the existing Site source-domain holds from editor handoff. This does not publish an article or expand the Site allowlist.

The source/photo reviewed Chả mực record previously passed the exporter's preliminary checks but actual deployed Site assessment returns `source_domain_needs_review` for dulich.quangninh.gov.vn. Added a conservative preflight copy of current safeSource policy, pinned to Site source429f0758af57119f78f74524dedea6d6c6835ed2. No changes to Site runtime, allowlist, approved text, approval, source URL, photo hash, quota or publisher.

Seven new tests cover approved-but-held Chả mực; allowed hosts/subdomains/default HTTPS443; host suffix spoofing, userinfo, nondefault/invalid ports and scheme; missing source; selecting the next eligible article; overlapping photo/content/source holds; and no claim of full eligibility. **77 tests pass** locally, on final branch [49108593255/job151062934911](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/actions/runs/49108593255/job/151062934911), and main [49108670582/job151063140217](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/actions/runs/49108670582/job/151063140217).

Independently compared Python source-hold results against actual deployed `assessFeedArticle` + `publicationIssues` for all37 raw source articles: **37 matched,0 mismatches,16 raw source-domain holds**. Export excludes12 previously published records; among25 staging records there are15 source-domain holds. This differs legitimately from raw37 and stored Site pending counters.

Main exporter output [dc8385c3639e1403559bb61ff91f785935ba6c5b](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/commit/dc8385c3639e1403559bb61ff91f785935ba6c5b):2 preliminary eligible,1 Bún bò Nam Bộ handoff,23 unique held; source15/content2/photo-or-source-review21 can overlap. Full eligibility remains false, autoPublish=false, publicationConfirmed=false. Original ready.json blob unchanged (`de4ecb50a721bc34db0aaf45b8502c0114ad9d60`). Raw approved articles remain available for review. [Handoff](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/blob/dc8385c3639e1403559bb61ff91f785935ba6c5b/out/site_import_candidate.json).

## Chả mực: image verified, article held

- Exact original [Commons JPEG](https://upload.wikimedia.org/wikipedia/commons/2/25/Ch%E1%BA%A3_m%E1%BB%B1c.jpg),1,416,421 bytes,2048×1536, SHA256 `9efdac8a06f16dbb1df4c132f085e615ae1b57c409229a20fdd17ef857f8f9bf`; matches owner-approved imageReview exactly. Downloaded and visually inspected: fried round squid patties on a plate; decorative herb. No brand/origin/retailer claim inferred from appearance.
- [Commons description/license](https://commons.wikimedia.org/w/index.php?title=File:Ch%E1%BA%A3_m%E1%BB%B1c.jpg&oldid=1125392423): own work by Hoangkid (Đặng Thái Hoàng),23June2013,CC BY-SA4.0 available. Original file kept unchanged; visible attribution/source/license required if used. PIL recognizes MPO container with JPEG image; no conversion or byte modification performed.
- The exact [approved article source](https://dulich.quangninh.gov.vn/Trang/ChiTietTinTuc.aspx?nid=2037) could not be opened by web retrieval; direct GET returned **HTTP503 in this attempt**. No current text evidence was verified. This does not establish a lasting outage of the provincial site or its cause.
- Actual Site source-domain gate also holds this source independently of that response. No source substitution, allowlist expansion or fake check timestamp. Article/photo were not deployed to production and no source/photo review table was changed. Existing Site stays version42/source429f0758af57119f78f74524dedea6d6c6835ed2.

## Publishing operation

Read latest checkpoint, PR18/current Food PRs and Actions of all three repositories before work; relevant latest runs completed.

- Food current source37/out25/handoff1. Site sync returned successful snapshot19:12:14.410VN,63live,new0,remaining0,lastErrornull. Today3/3 articles remain used; no additional import or quota reset. Snapshot before exporter merge is not proof that importer consumed the new handoff diagnostics.
- **New QUEUED receipt from existing Food publisher**: [49108133380/job151061412724](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/actions/runs/49108133380/job/151061412724)19:13:48VN accepted Bánh khúc `6b1e8bfc74fb1334094e0069`,due2026-12-14T01:30Z=**14/12/2026 08:30VN**. Source [canonical](https://an-ngon-co-deal.bvthn-1903.chatgpt.site/bai-viet/banh-khuc-ha-noi/). This is QUEUED, not Sent/Published. No manual publisher run or duplicate creation.
- Earlier Bánh xèo receipt remains due19:30 today; actual Sent/permalink not independently read this run. Last verified Nem/Bánh cốm Sent receipts remain historical evidence, not fresh full-channel queue status.
- PC Metricool exact NAS465264357 stillPENDING19:30VN at current read. Do not create it again. PC web battery PR27 remains DRAFT; no new eligible approved article verified for web publication.
- TikTok [approved publisher49106258869/job151055453605](https://github.com/haidtbasaomh-blip/pc-gia-tot/actions/runs/49106258869/job/151055453605)18:53:53VN:MX_APPROVED_QUEUE_EMPTY,0Bufferaction. Media newest CN017 review unchanged. This is not current whole-channel inventory or proof of0posts today. Do not approve CN001/CN016/CN017 or repost the four published10–12Dec videos.
- PR18 remains draft c995464a0fc9c0caab904ea9a976b4fcfed356f6; no unsafe D1 staging or production release attempted.

## Rollback / next

Revert mergeac3b92851eae018afab7cf59d7158cb4efd68940 and regenerate out through the existing exporter to roll back the diagnostic; no live data, ledger or R2 restore. No schedules, security credentials, publishing configuration or paid resources changed.

Next read PR14/out main before editing again; don't repeat this preflight fix. Recheck Chả mực source when accessible and resolve domain policy through explicit evidence review, retaining approvals/hash; a valid picture alone never makes the article publishable. After19:30 reconcile actual NAS/Bánh xèo status and permalink, and later verify Bánh khúc sentAt/permalink after its real due time. **117 unique codes,78 accepted/39 open,2/6 separate,0/4 groups**; this diagnostic and image QA do not accept another whole task.
