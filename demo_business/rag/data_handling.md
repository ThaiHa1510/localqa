# Quy trình dữ liệu CRM giả lập

Import CSV lead chạy trong một transaction; nếu một dòng lỗi thì toàn bộ tệp không được ghi vào cơ sở dữ liệu.

Tệp CSV import lead phải có đúng các cột lead_id, customer_id, source, status, owner, created_at, qualified_at và won_at.

Mọi số tiền trong cơ sở dữ liệu lưu bằng số nguyên VND, không dùng số thực để tránh sai số làm tròn.

Công nợ phải thu của một hóa đơn bằng phần dương của tổng gồm VAT sau điều chỉnh trừ tiền thu ròng đến hết ngày báo cáo.

Hóa đơn quá hạn là hóa đơn issued có due_date trước ngày báo cáo và công nợ phải thu còn lớn hơn 0.

Báo cáo tháng phải ghi rõ phiên bản định nghĩa chỉ số đang dùng để người đọc đối chiếu.
