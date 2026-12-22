# Định nghĩa chỉ số CRM và tài chính

Phiên bản crm-v1.0 áp dụng cho doanh nghiệp giả lập An Phú CRM.

Lead mới là bản ghi lead có created_at nằm trong tháng báo cáo.

Tỷ lệ thắng cohort bằng số lead có won_at đến hết ngày chốt chia cho số lead tạo trong kỳ, nhân 100. Mặc định chốt cuối tháng. Nếu không có lead thì tỷ lệ là N/A.

Deal thắng theo ngày thắng là số lead có won_at nằm trong tháng báo cáo. Chỉ số này có thể khác số lead thắng thuộc cohort.

Doanh thu hóa đơn chưa VAT là tổng net_amount_vnd của hóa đơn issued có issue_date nằm trong tháng. Hóa đơn void bị loại.

VAT đầu ra theo hóa đơn phát hành bằng tổng số VAT từng hóa đơn issued trong kỳ. Mỗi hóa đơn lấy net_amount_vnd nhân vat_rate_bps chia 10000 và làm tròn nửa lên đến VND. Đây là quy tắc mô phỏng.

Tiền đã thu trong tháng là tổng amount_vnd từ payments có paid_at nằm trong tháng, không phụ thuộc ngày phát hành hóa đơn.

Tiền thu ròng bằng tiền đã thu trong kỳ trừ tiền hoàn theo ngày hoàn trong kỳ.

Ngày chốt as_of sau cuối tháng chỉ kéo dài thời gian quan sát nhóm lead tạo trong kỳ. Ngày chốt giữa tháng giới hạn cả doanh số và lead đến hết ngày đó.

Phiếu điều chỉnh giảm làm giảm giá trị hóa đơn và VAT tương ứng. Khoản hoàn tiền chỉ giảm tiền thực thu, không tự làm giảm giá trị hóa đơn.

Số dư có của khách là phần đã thu ròng vượt giá trị hóa đơn sau điều chỉnh. Báo cáo tách riêng từng hóa đơn trước khi cộng.

Lead lost thiếu ngày mất được xếp vào nhóm chưa rõ trạng thái lịch sử và vẫn nằm trong mẫu số cohort.

Tỷ lệ đăng ký Bank Marketing bằng số quan sát có nhãn yes chia tổng quan sát trong nhóm. Dữ liệu này không chứa doanh thu An Phú.
