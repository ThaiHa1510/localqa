# Thuật ngữ CRM giả lập An Phú

Trạng thái lead new nghĩa là lead mới ghi nhận, chưa được nhân viên kinh doanh đánh giá.

Trạng thái lead qualified nghĩa là lead đã được xác nhận có nhu cầu và ngân sách, ngày xác nhận lưu ở cột qualified_at.

Trạng thái lead won nghĩa là lead đã ký hợp đồng, bắt buộc có won_at; lead không ở trạng thái won thì won_at phải để trống.

Trạng thái lead lost nghĩa là lead đã dừng theo đuổi. Lead mất vẫn thuộc mẫu số của tỷ lệ thắng.

Nguồn lead hợp lệ gồm Website, Facebook, Referral và Event; giá trị khác bị cơ sở dữ liệu từ chối.

Cột owner của lead là nhân viên kinh doanh phụ trách, dùng tên giả trong dữ liệu mô phỏng.

Hóa đơn có trạng thái issued là hóa đơn đã phát hành; trạng thái void là hóa đơn đã hủy.

Thuế suất VAT lưu ở cột vat_rate_bps theo đơn vị basis point, ví dụ 1000 tương ứng 10%.
