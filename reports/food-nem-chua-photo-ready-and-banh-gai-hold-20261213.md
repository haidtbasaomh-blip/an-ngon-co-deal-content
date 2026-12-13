# Food — Nem chua rán: original photo deployed; article not published
13/12/2026, Asia/Ho_Chi_Minh. This run completed image/source readiness for an already approved article. No owner approval was invented or changed.

## Deployment and rollback
- Existing public Site: https://an-ngon-co-deal.bvthn-1903.chatgpt.site
- Before: version41, source `80fd778847e886015bd46cda1d5ef213c8667f04`.
- Review branch: `review/nem-chua-ran-original-photo-20261213`.
- New source: `429f0758af57119f78f74524dedea6d6c6835ed2`; native saved version42 `appgprj_6af7dc2735f4819199c24aded5106f37~appgver_1014cb4c72d48191bb2f7838aa110fbb`.
- Deployment `appgdep_6b1e634992788191aee8019edf319e57` succeeded at2026-12-13T09:20:19.670473Z (16:20:19VN), same public audience and env revision2.
- Archive SHA256 `eb76a3e50370d8b79dad1a5cbfab3a85b26490dc266676b408a6fa308c40d2d7`,26,132,480bytes.
- Rollback source only: redeploy saved version41 `appgprj_6af7dc2735f4819199c24aded5106f37~appgver_081ac4fc6c188191b07b316609177a33`. Keep R2 article/queue state, approvals and quotas intact; this patch has no data migration.
- Changes are exactly original JPEG, exact approved candidate fixture, one hash-bound photo review entry and rebuilt Worker bundles. No importer/quota/approval logic, runtime storage binding or publisher changes.

## Exact approved source and photo
Main [ready.json](../ready.json) and [out/ready.json](../out/ready.json) already contain `nem-chua-ran`, approved=true, editorialStatus=approved, publicationStatus=ready_for_site. The article, attribution fields and owner approval remain unchanged. Actual scope is preparing the photo gate, not approving another article.
- Title: “Nem chua rán: hiểu đúng món ăn vặt trước khi gọi”.
- [Exact source URL retained](https://beta-v2.vietnam.travel/vi/things-to-do/ha-noi-food-guide-best-street-food-dishes-sample). Web lookup could not retrieve this URL, then direct public HTTPS read returned200,73,327bytes. HTML text was parsed with scripts/styles removed, and the already approved evidence sentence was found: “phô mai que và nem chua rán cũng được bán cùng với bánh gối.” No source URL substitution, invented restaurant, price or current offer.
- [Commons file](https://commons.wikimedia.org/wiki/File:Nem-chua-ran2.jpg), Group6gma04, [CC BY-SA4.0](https://creativecommons.org/licenses/by-sa/4.0/). Commons records a2023 levels adjustment byKittycataclysm; this project reused the current approved JPEG unchanged, not a newly edited image.
- Actual JPEG viewed: fried nem with cucumber and dipping sauce.500×392px,48,424bytes, SHA256 `738ea69797775474227ff701a90a9558653dbb32bf5a72f8088f6673e8a19b45`, identical to the prior approved record. No crop, resize or synthetic image.
- Candidate identity SHA256 per importer `ab4c2a2183b61aca7bd146f8b9a5798201007e8ae233c2ddaf66836429e21e25`. Hash includes article fields, exact source evidence, photo URL, credit and license.
- File added: `web/assets/verified-food/nem-chua-ran.jpg`; fixture `tests/fixtures/nem-chua-ran-approved-candidate.json`. Existing source metadata changes remain guarded by exact identity/hash.

## Tests before deployment
Actual commands all exited0:
```text
node scripts/build-worker.mjs
bash scripts/build.sh
node scripts/validate-artifact.mjs
node tests/github-sync.mjs
node tests/github-runtime.mjs
node tests/approval.mjs
node tests/daily-limit.mjs
node tests/structured-data.mjs
```
Actual output:
```text
Bundled 209 web assets
Built /tmp/viglacera-food-banh-gai-20261213/.sites-checkout/dist
Artifact is valid ESM and exports default.fetch
GitHub sync passed: 37 held, deduplication, protected IDs, invalid source/image, source evidence, repeated sync and schema validation
Pending view dedupe passed: public identical content hidden, archive retained, changed candidate held
Real-photo gate passed: missing photo, synthetic photo, unchecked subject and missing rights all stay private
Licensed photo gate passed: verified original bytes and attribution, hash mismatch, noncommercial license, wrong source and draft remain private
Runtime sync passed: pinned fetch, real conditional writes/readback, cooldown, failure preservation and private waiting articles
Reviewed dishes each imported once via verified review, original bytes, attribution, public URL, RSS and sitemap
Approval/RSS regression, 51 articles preserved, exact legacy decision, affiliate commission/matching/expiry gates and 2,000 draft audit passed
Daily quota passed: oversized publication held, approved sample accepted within remaining quota, invalid content and duplicates cause zero partial writes
Daily limit passed: 3 per Vietnam day, retry, midnight rollover, existing publications and unique ID counting
{"passed":true,"articlesWithValidSchema":53,"canonicalAndOgMatch":true,"noInventedDatesAuthorsOrLicenses":true,"scriptInjectionEscaped":true}
```
The runtime test imports every reviewed fixture exactly once in isolated mock storage and verifies actual bundled JPEG bytes/SHA, visible source/license/creator attribution, article URL, OG, RSS and sitemap. Negative tests retain rejection for unapproved drafts, wrong source/hash, noncommercial rights, oversized quota and duplicates.2,000drafts preserved. Test import counts are not live publications.

## Live readback after deployment
- [Photo](https://an-ngon-co-deal.bvthn-1903.chatgpt.site/assets/verified-food/nem-chua-ran.jpg): HTTP200,image/jpeg,48,424bytes, SHA matches the approved original.
- [Article URL](https://an-ngon-co-deal.bvthn-1903.chatgpt.site/bai-viet/nem-chua-ran/):404 before and after. It is not a published permalink.
- [RSS](https://an-ngon-co-deal.bvthn-1903.chatgpt.site/rss.xml):HTTP200, does not include that article.
- [Sync](https://an-ngon-co-deal.bvthn-1903.chatgpt.site/api/github-sync/status):HTTP200, lastSuccess2026-12-13T09:16:14.252Z, received25/new0/remaining0/total63/lastError=null. This is the cached sync preceding deployment, not proof that the newly prepared article has been imported.
- Today remains3/3website publications. No quota reset, forced importer run, guessed publication date or manually inserted article. Normal importer can consider this item on a later permitted Vietnam day; confirm actual URL/pubDate/RSS before recording PUBLISHED.

## New hold found while selecting work: Bánh gai
The initial candidate was `banh-gai-lam-qua`. Its original1,227,468byte JPEG matches approved SHA `447d717940a06f10e3dcc54a28fe0a93c90f4e6c700ec7c0d649a208e7fb71e3`; actual image viewed. [Source paragraph](https://csdl.vietnamtourism.gov.vn/shop/?item=656) and [Lionel Ng / CC BY-SA2.0](https://commons.wikimedia.org/wiki/File:Banh_gai.jpg) were re-read.
However, evaluating the exact approved candidate with the existing production source function returns:
```json
{"id":"banh-gai-lam-qua","approved":true,"editorialStatus":"approved","publicationStatus":"ready_for_site","reasons":["template_unverified"],"matchedBodyText":"rõ ràng hơn là dựa vào một câu chuyện truyền miệng chưa kiểm chứng."}
```
The existing publicationIssues regex flags “chưa kiểm chứng” anywhere in the body. That phrase is in an editorial caution in this approved article. The first expanded runtime test therefore held this item instead of importing it. This is an offline reproduction against unchanged production code, not a newly observed site outage.
**No guard bypass or approved-text edit.** The Bánh gai photo/fixture/review entry were removed from this release before the passing tests; no Bánh gai asset or source evidence override was deployed. Keep this issue separate for a narrowly tested content-guard review; do not silently auto-approve or weaken validation.

## Operational snapshot
- Read checkpoint/Actions/PRs before changes. PC and Food independent publishers retained.
- Metricool live brand8097086: NAS465264357 PENDING19:30VN; no duplicate schedule.
- Food Facebook Bánh xèo6b1e381a2efac0defcfd2aae has an accepted queue receipt for19:30VN from49075732102/job150959197217; no newer Sent claimed or retry sent. Nem/Bánh cốm last verified2Sent today.
- Food main37ready/25out/1handoff. No recreation of the previous Bún bò Nam Bộ photo or the independent Bánh tráng trộn PR7.
- TikTok media latest remainsCN017review. No new exact-SHA approval verified, no posting/reposting.
- Counts unchanged **78/117,39open;2/6;0/4**. Article/photo readiness, live asset deployment, queue receipt and actual article publication remain separate.

Next: read this checkpoint/version42 before edits; do not prepare the Nem photo again. Check actual new-day importer receipt before accepting publication; retain the Bánh gai guard issue until resolved with evidence.
