# Food — đồng bộ chốt nội dung trước bàn giao Site, 13/12/2026 17:22 VN

Đã sửa và đưa lên main bằng [PR #13](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/pull/13), merge [680c3aa2a969afb20df0da5489fe16bd2fa26d5b](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/commit/680c3aa2a969afb20df0da5489fe16bd2fa26d5b). Đây là sửa bộ xuất staging/handoff; **không phải biên nhận xuất bản**.

## Nguyên nhân và kết quả

Site hiện hành giữ `template_unverified` khi templateBased hoặc body/intro khớp biểu thức `bản nháp|khung làm việc|chưa kiểm chứng|cần biên tập`, không phân biệt hoa thường. Bộ xuất GitHub trước đây chỉ kiểm nguồn/ảnh cho handoff nên có thể chọn bài vẫn bị chốt này.

Đã bổ sung kiểm tra bảo thủ đúng biểu thức hiện hành vào `scripts/prepare_feed.py`. Bài có chốt vẫn còn nguyên trong nguồn/staging để biên tập, nhưng không được chọn sang handoff. Không sửa body, quyền duyệt, nguồn, chốt Site, hash, quota hay publisher. Không tự phân loại câu “chưa kiểm chứng” trong Bánh gai là được miễn chốt. Không tuyên bố đã giải quyết biên tập của Bánh gai.

Main exporter đã tự xuất bằng CI, commit [e636b2cd83e581017ac91879bf1cfb1773300c2d](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/commit/e636b2cd83e581017ac91879bf1cfb1773300c2d):

- Nguồn gốc 37 bài; `ready.json` blob vẫn `de4ecb50a721bc34db0aaf45b8502c0114ad9d60`, giống trước sửa.
- Live inventory 63 bài; loại đúng 12 bài đã công khai khỏi lô staging, còn 25 bài. Không xóa hay nhập lại bài đã có.
- Handoff: 3 bài qua kiểm tra sơ bộ nguồn/ảnh/nội dung, chọn 1 Bún bò Nam Bộ. Con số 3 **không chứng minh** đủ mọi chốt production hoặc quyền xuất bản ngay.
- `siteContentHolds`: Bún ngan (`bun-ngan`) và Bánh gai (`banh-gai-lam-qua`), đều `template_unverified`.
- 21 bài thiếu điều kiện ảnh/nguồn, 2 bài có chốt nội dung; hai tập có giao nhau. `heldTotal=22` là số bài duy nhất bị giữ, không cộng 21+2 thành 23.
- `completeSiteEligibilityVerified=false`, `autoPublish=false`, `sitePublicationConfirmed=false`. Site vẫn kiểm độc lập nguồn/ảnh/hash/trùng/quota/ngày.
- [Handoff đã xuất](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/blob/e636b2cd83e581017ac91879bf1cfb1773300c2d/out/site_import_candidate.json), [manifest](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/blob/e636b2cd83e581017ac91879bf1cfb1773300c2d/out/manifest.json).

## Kiểm chứng

- **70/70 tests offline** trên final branch [49097666174/job151028306535](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/actions/runs/49097666174/job/151028306535) và main [49097748189/job151028553606](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/actions/runs/49097748189/job/151028553606).
- Tám test mới: đúng hai ID nguồn hiện hành, body/intro/hoa thường/template flag, câu thận trọng vẫn giữ nguyên và không mất duyệt, bỏ bài bị giữ để chọn bài tiếp theo, đếm giao nhau, live inventory không đọc được không giải phóng candidate, không tự tuyên bố đủ mọi chốt, bài chưa duyệt vẫn bị từ chối. Các test chống trùng/retry/quyền publisher trước đó vẫn đạt.
- Branch CI không ghi main; sau merge, main CI xuất lô staging qua luồng hiện hữu. Không chạy tay publisher.
- [Sync public](https://an-ngon-co-deal.bvthn-1903.chatgpt.site/api/github-sync/status) snapshot thành công 17:04:13.918 VN: total63, received25, publishedNew0, remainingBefore0, lastError=null. Giữ 3/3 ngày 13/12. Lượt GET theo dõi thông thường, không reset hoặc ép nhập. Không coi thời điểm sync trước merge là chứng minh đã dùng bản exporter mới.

## Vận hành 5 kênh trước sửa

| Kênh | Bằng chứng và phạm vi |
| --- | --- |
| Web PC | Chưa xác minh bài mới hôm nay trong lượt này. Bài pin ở [PR27](https://github.com/haidtbasaomh-blip/pc-gia-tot/pull/27) là DRAFT, không tự duyệt/nhập. |
| Web Food | 63 live; quota hôm nay đã 3/3; không xuất bản thêm. |
| FB PC | Đọc trực tiếp Metricool brand8097086: tháng12 có14PUBLISHED/1PENDING; NAS465264357 PENDING19:30VN, không tạo lại; không có PUBLISHED ngày13/12 trong dữ liệu Planner trả về. Giữ15/20 suất đã dùng/giữ theo giới hạn đã đối soát, không nạp song song lịch PC riêng. |
| FB Food | Giữ hai Sent có sentAt/permalink theo [snapshot12:50](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/actions/runs/49073627851/job/150952583027). Bánh xèo Buffer6b1e381a2efac0defcfd2aae có biên nhận [Queued13:15](https://github.com/haidtbasaomh-blip/an-ngon-co-deal-content/actions/runs/49075732102/job/150959197217), due19:30VN, chưa xác minh Sent mới. Không gửi lại. Queue/lỗi toàn kênh hiện thời chưa đọc độc lập trong lượt này. |
| TikTok | Media Actions mới nhất vẫn CN017 review; không có phê duyệt mới xác minh. [MX publisher12:46](https://github.com/haidtbasaomh-blip/pc-gia-tot/actions/runs/49073229910/job/150951341615) ghi MX_APPROVED_QUEUE_EMPTY,0Bufferaction; đây không phải inventory toàn kênh17giờ. Hàng đợi/Analytics/số đăng hôm nay hiện thời chưa xác minh. Không đăng lại4video10–12/12 hoặc tự duyệt CN001/CN016/CN017. |

Đã đọc checkpoint gần nhất, PR mở và Actions ba repo trước làm. Hai PR Food7/9 không sửa cùng hai file; không ghi đè nội dung concurrent. PR18/chặn D1 staging và nguồn giá không được nới để triển khai. Không tạo lịch hay chi phí.

## Rollback và lượt tiếp

Revert merge `680c3aa2a969afb20df0da5489fe16bd2fa26d5b` để khôi phục hai file code, rồi để luồng xuất hiện hữu tái sinh out khi cần. Bản nguồn trước sửa `12f23fb15537cd8cb3b19610efc51d875a6ec284`; không khôi phục đè kho live, R2, ledger, phê duyệt hoặc quota.

Lượt sau đọc report/PR13 và out main trước làm, không sửa lại bộ diagnostic này. Sau19:30VN đối soát NAS/Bánh xèo bằng trạng thái actual/permalink; ngày VN mới chờ importer hiện hữu cho Bún bò/Nem theo quota và kiểm URL/RSS thật. Hai bài có chốt cần giải quyết biên tập theo quyền gốc, không tự duyệt sửa chữ. **117 mã duy nhất,78 nghiệm thu/39 mở;2/6;0/4**, không tăng nghiệm thu từ diagnostic.
