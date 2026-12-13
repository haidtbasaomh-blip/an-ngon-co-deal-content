# Food — Bún bò Nam Bộ: ảnh gốc đã triển khai, bài chưa xuất bản
Thời điểm đối soát: 13/12/2026, khoảng 11:22–11:26 (Asia/Ho_Chi_Minh).

## Kết quả
**Ảnh/source readiness DEPLOYED; article APPROVED/READY_FOR_SITE, chưa QUEUED/PUBLISHED mới trong lượt.**
Đã bổ sung JPEG nguyên bản vào Site hiện tại và ghim đúng hash nội dung của ứng viên chủ duyệt. Không sửa nội dung, phê duyệt, ngày xuất bản, quota, publisher hoặc dữ liệu R2 thủ công.

- Site hiện hữu: https://an-ngon-co-deal.bvthn-1903.chatgpt.site
- Source trước: `b4606f82cc0da34ae5feabc40f227bcf9e6f6c59`, version40.
- Nhánh review cục bộ: `review/bun-bo-nam-bo-original-photo-20261213`; gói build đã kiểm thử trước triển khai. Source helper commit/push có kiểm tra fast-forward; checkout sạch sau hoàn tất.
- Source mới: `80fd778847e886015bd46cda1d5ef213c8667f04`, version41.
- Version41 ID: `appgprj_6af7dc2735f4819199c24aded5106f37~appgver_081ac4fc6c188191b07b316609177a33`.
- Deployment: `appgdep_6b1e1d774b648191823534c87a448beb`, **succeeded**, 2026-12-13T04:22:23.657528Z. Cùng project/audience public, env revision2.
- Archive SHA256: `022c61e18eb21a7279d7c18ef744d433bd9e9150cac52f016b6950ec46d9c056`, 26,071,040byte.
- Rollback: deploy lại version40 đã lưu `appgprj_6af7dc2735f4819199c24aded5106f37~appgver_834173f7bd108191a256f3a243067a6b`; archive SHA256 `be76595a3fa79225affb3781f59c7646503e3b8ffd55ee65bcf16b7f70a21d37`. Không khôi phục/ghi đè kho bài khi chỉ rollback source ảnh.

## Phê duyệt, ảnh và nguồn
Ứng viên `bun-bo-nam-bo-ha-noi`, “Bún bò Nam Bộ ở Hà Nội: đọc phần rau và nước trộn”.
[Handoff chủ duyệt](../out/site_import_candidate.json) và [feed đang dùng](../out/ready.json) có cùng đối tượng bài, không khác trường nào khi đối chiếu; approved=true, editorialStatus=approved, publicationStatus=ready_for_site. Đọc main trước thay đổi; ready.json37, out/ready.json25, handoff1.
- [Nguồn món Vietnam Tourism](https://vietnam.travel/things-to-do/explore-relax-play-northern-vietnam) đã đọc lại đoạn bún bò Nam Bộ. Giữ nguyên URL/evidence trong bản chủ duyệt.
- [Ảnh Commons](https://commons.wikimedia.org/wiki/File:Bun_Bo_Nam_Bo.jpg), tác giả fabulousfabs; [CC BY2.0](https://creativecommons.org/licenses/by/2.0/), được dùng thương mại có ghi công.
- Đã xem ảnh gốc: đúng món bún bò Nam Bộ, không sửa ảnh. Kích thước3648×2736;1,386,259byte; SHA256 `a4ea5226a8871142e20421068c2b2778a3c4d61992327a71c1eba3b6599959ed`.
- Candidate hash theo đúng thuật toán importer: `59ce887fd81bcbfa1bf7352c86dc7918eada043a6d6f20ae81c769334962b7f9`.
- Source thay đổi: thêm `web/assets/verified-food/bun-bo-nam-bo-ha-noi.jpg`, fixture exact approved article `tests/fixtures/bun-bo-nam-bo-ha-noi-approved-candidate.json`, một entry `web/verified-github-photo.json`, rebuild worker/dist. Logic importer/quota/approval không đổi.
- [Ảnh live](https://an-ngon-co-deal.bvthn-1903.chatgpt.site/assets/verified-food/bun-bo-nam-bo-ha-noi.jpg): **HTTP200, image/jpeg,1,386,259byte, SHA đúng nguyên bản**.

## Kiểm thử
Đạt các lệnh kiểm tra hiện hữu trước deploy:
```text
node --check web/app.js
node --check web/widgets.js
node tests/integration.mjs
node tests/content.mjs
node build.mjs
node scripts/build-worker.mjs
bash scripts/build.sh
node scripts/validate-artifact.mjs
node tests/publishing.mjs
node tests/access.mjs
node scripts/audit-drafts.mjs
node tests/approval.mjs
node tests/github-sync.mjs
node tests/github-runtime.mjs
node tests/structured-data.mjs
node tests/daily-limit.mjs
```
Kết quả: integration73checks;2000drafts được giữ, eligible0, newlyPublished0 trong audit thử; artifact ESM default.fetch hợp lệ; kiểm auth/quyền/dedup/retry/hash sai/ảnh sai/quyền phi thương mại tiếp tục chặn; runtime import từng món đã review đúng một lần với original bytes+attribution+canonical/OG+RSS/sitemap; structured data53 bài thử hợp lệ, không sáng tác ngày/tác giả/giấy phép; quota3/ngày VN/retry/chuyển ngày/uniqueID đạt. Số liệu test là môi trường giả lập, không tính là bài live.
Generated draft-audit timestamp chỉ là kết quả local, không đưa vào commit.

## Live sau triển khai
[Sync status](https://an-ngon-co-deal.bvthn-1903.chatgpt.site/api/github-sync/status) trả HTTP200:
```json
{"ok":true,"lastSuccessAt":"2026-12-13T04:12:15.289Z","lastAttemptAt":"2026-12-13T04:12:12.783Z","lastError":null,"lastResult":{"received":25,"publishedNew":0,"unchanged":0,"pending":27,"conflicts":0,"newURLs":[],"batchSize":3,"dailyLimit":3,"remainingBefore":0,"timezone":"Asia/Ho_Chi_Minh"},"publishedFromGitHub":10,"pending":26,"pendingStored":27,"publishedTotal":63}
```
Status trên giữ lần sync gần nhất trước deployment; không dùng nó làm bằng chứng importer mới đã xuất bản bài. Không ép refresh/cooldown hoặc reset quota.
- Quota hôm nay đã3/3,63bài live tổng; không nhập thêm.
- [URL bài dự kiến](https://an-ngon-co-deal.bvthn-1903.chatgpt.site/bai-viet/bun-bo-nam-bo-ha-noi/) **404 cả trước và sau**, chưa là permalink xuất bản.
- [RSS](https://an-ngon-co-deal.bvthn-1903.chatgpt.site/rss.xml) **HTTP200**, không chứa ID Bún bò Nam Bộ. Đây đúng trạng thái chưa công khai bài; không ghi nhận mất bài.
- Đợi lượt importer hiện hữu khi sang ngày VN, còn quota và phê duyệt/hash vẫn khớp; lúc đó phải đọc actual newURL/pubDate/RSS rồi mới ghi PUBLISHED. Chưa cam kết tự đăng chính xác lúc00:00 vì importer theo lượt truy cập/cooldown.

## Publisher và việc độc lập
Đã đọc checkpoint/PR/Actions trước làm. Food main5run mới nhất đều completed; [QA live49061244805](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/actions/runs/49061244805) success không thay biên nhận xuất bản.
- Food FB: bằng chứng gần nhất09:17VN, Bánh cốm Buffer6b1dfb4fbee0e9daaeb33309 QUEUED12:30VN; Nem rán Sent có [permalink](https://www.facebook.com/122100442701550247/posts/122118120369550247). Không chạy tay/retry hay gửi lại; lượt này không xác minh Sent mới.
- PC FB live Metricool brand8097086 có1PENDING465264357 due19:30VN; không tạo lịch song song.
- TikTok gần nhất07:30log49046011582/job150863475790:16Sent,4draft,0scheduled,0failed; không coi đây là kiểm toàn bộ công khai hiện tại. Chưa có bản duyệt mới xác minh, không gửi CN016/CN017.
- Web PC chưa xác minh bài mới trong lượt. [Daily49059990832](https://github.com/haidtbasaomh-blip/pc-gia-tot/actions/runs/49059990832) vẫn10giá thiếu/68giá cần đối chiếu, không lỗiảnh/HTTP mới; cùngfingerprint đã chặn cảnh báo trùng.
- [Price audit49065477372](https://github.com/haidtbasaomh-blip/pc-gia-tot/actions/runs/49065477372) khớp68record lưu, ambiguous0 nhưng không chứng minh giá nguồn mới. Tìm exactSKU Lazada3321382171 và3265497257 không lấy được giá khớp; không sửa giá, không suy ra Lazada sập.
- Giữ **78/117,39mở;2/6;0/4**. Đây hoàn thiện nguồn/ảnh cho một bài đã duyệt, không nghiệm thu thêm tiêu chí.

Lượt sau: kiểm actual sync/URL/RSS khi quota ngày mới cho phép, không thêm lại asset hoặc duyệt lại; đối soát Bánh cốm sau12:30 bằng Sent/permalink; tiếp tục việc độc lập đủ quyền.
