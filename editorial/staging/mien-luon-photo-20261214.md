# Miến lươn — ảnh thật đã kiểm, chỉ staging (14/12/2026)

- Bài `mien-luon` đã có approved=true/editorialStatus=approved trong main; lưu nguyên snapshot trong JSON. PR này không thay ready.json/out hay tạo phê duyệt nội dung mới.
- Ảnh gốc [Mien luon Hang Dieu.JPG](https://commons.wikimedia.org/wiki/File:Mien_luon_Hang_Dieu.JPG), Rungbachduong, [CC BY-SA3.0](https://creativecommons.org/licenses/by-sa/3.0/), cho phép thương mại với ghi công và điều kiện giấy phép. Cần hiển thị tên ảnh/tác giả/nguồn/linklicense, không gợi ý tác giả bảo chứng.
- Đã xem ảnh thực tế: bát món nước với miến/lươn/rau; mô tả Commons là miến lươn Hàng Điếu chụp2007. Chỉ minh họa một biến thể trong bài, không ảnh hiện tại của quán/giá/khẩu phần. Giữ JPEG nguyên bản, không resize/crop.
- 787018bytes, JPEG2592×1944, SHA256 `deaa86c22cfc0e3ea4f2ea4419d263a7309bead1ccf27a17457ed0f21eca4a36`, Git blob `081973a84bff91430ca5ac8d82eeb5c34b8ac67d` khớp phép tính Git trên bytes gốc. Tệp truyền đầu tiên không khớp hash đã bị loại, không đưa vào tree. Chỉ blob đúng được tham chiếu trong PR.
- Đã đọc lại URL nguồn VietnamTourism hiện có của bài:HTTP200/73327bytes, có mục miến xào lươn và lựa chọn miến trộn lươn. Không thay nguồn, nội dung, giá hay ngày bài.
- Sites xác nhận quyền owner/currentversion42; bước mởsource bằng helper trả `Unable to prepare the Site.`. Đây là lỗi chuẩn bị chưa rõ nguyên nhân, không là bằng chứng thiếu quyền. Không đổi Site/credential/binding/approval gate để vượt chặn; tiếp tục chuẩn bị ảnh độc lập.
- Chưa nhập CMS/chưa deploy/chưa lên lịch/chưa published. Chưa kiểm toàn kho/private drafts cho ID này. Cần chốt exactcandidate/source/photo và test importer/attribution/quota/rollback trên source Site hiện hành trước triển khai. Không lấy workflowSuccess làm biên nhận bài.

Rollback: đóng PR này; không cần rollback production vì không thay website hoặc dữ liệu. Parent nhánh: 4e9cc1f8a9fd46040c315b02f116ed7c639d7466.
