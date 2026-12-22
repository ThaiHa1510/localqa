# LocalQA CRM V1 · Báo cáo theo ngày chốt

[Bản đồ phát triển](roadmap.md) · [Kiểm tra V1](nghiem-thu.md) · [Mẫu tháng 11](bao-cao-2026-11.md) · [Nguồn CRM](nguon-crm.md)

Bản thử nghiệm chạy ngoại tuyến bằng Python 3.10+ và SQLite. Tất cả lệnh bên dưới xuất phát từ thư mục LocalQA. Chạy bộ kiểm tra bằng `python3 accept_v1.py`. Không cần Ollama hoặc khóa API để lập báo cáo.

## Khởi tạo an toàn

Chọn **một** cách tạo database. Nếu đã có company_v1.sqlite3, dùng trực tiếp lệnh báo cáo. Trên máy làm việc, V1 đã được tạo từ bản sao database cũ. File ZIP chỉ gồm source, seed và dữ liệu mở đã gộp.

```bash
# Bản mới với 10 lead mẫu
python3 demo_business/setup_database.py

# Hoặc nâng cấp từ bản cũ, giữ cả các dòng đã import
python3 demo_business/db_v1.py --from-db demo_business/company_demo.sqlite3
```

Khởi tạo mới chạy schema.sql, seed.sql, v1.sql. Di chuyển từ v0 dùng SQLite backup và chỉ chạy thay đổi bổ sung trên bản sao. Khi đích trùng tên, db_v1.py dừng. setup_database.py giữ nguyên file hiện hữu. Có thể chọn tên khác bằng --dest rồi truyền --db khi báo cáo. Đừng nhập lại LED-011 nếu nó đã có ở nguồn. Trước khi dùng dữ liệu khác hãy kiểm tra schema, ánh xạ trạng thái và sao lưu.

## Đọc và kiểm tra kết quả

```bash
python3 demo_business/run_report.py --month 2026-11
python3 demo_business/run_report.py --month 2026-11 --as-of 2026-12-06
python3 demo_business/run_report.py --month 2026-11 --json --out nov-v1.json
python3 demo_business/run_report.py --verify nov-v1.json
python3 demo_business/run_report.py --month 2026-12 --out dec-v1.md
```

--out chỉ tạo file mới. --verify tính lại trong một giao dịch chỉ đọc và so sánh đầy đủ JSON. Nếu số tiền, đơn vị gắn với khóa, kỳ, phân nhóm hoặc phiên bản thay đổi thì lệnh thất bại. Đây là đối chiếu với database hiện tại. Nó không xác thực chữ ký, không đọc lại Markdown và không chứng minh chứng từ gốc đúng. Mỗi báo cáo có sáu kiểm tra gồm cohort, phân nhóm, sổ giao dịch, tổng gồm VAT, cân đối công nợ và tuổi nợ.

## Từ câu hỏi đến truy vấn

| Câu hỏi | Hàm hoặc truy vấn | Quy tắc |
|---|---|---|
| Nhóm lead tháng 11 chuyển đổi bao nhiêu? | sql/cohort.sql | Chốt 30/11 có 1 trên 5. Chốt lại 06/12 có 2 trên 5 do LED-008 ký ngày 06/12. |
| Có bao nhiêu deal ký trong tháng 11? | metrics_v1.crm | Đếm won_at trong kỳ, kể cả lead tạo tháng trước. Kết quả là 3. |
| Vì sao số hóa đơn khác tiền thu? | sql/balances.sql | Phát hành theo issue_date, thu theo paid_at. Từng khoản được cộng theo hóa đơn trước khi nối bảng. |
| Số liệu có khớp sổ không? | controls.reconcile | Đối chiếu độc lập tổng giao dịch và kiểm tra đẳng thức số dư. |
| Công nợ nào quá hạn? | metrics_v1.finance | Tính từng hóa đơn rồi chia nhóm đến hạn, 1–30, 31–60, 61–90 và trên 90 ngày. |
| Quy trình tính chỉ số? | rag/ và app.py | Giải thích định nghĩa có dẫn nguồn. Lệnh báo cáo riêng mới đọc số liệu SQL. |

Ngày chốt tính hết ngày theo lịch nghiệp vụ, định dạng ISO. Chốt trong tháng giới hạn cả giao dịch và tập lead. Chốt sau tháng chỉ mở rộng thời gian quan sát trạng thái cohort. Không có lead trả null trong JSON và N/A trong Markdown. Phần trăm trong JSON là chuỗi thập phân hai chữ số. So sánh với bản cũ cần lưu ý thay đổi kiểu này.

## Tiền, hoàn trả và kiểm soát

- Số tiền dùng VND nguyên. VAT giả lập làm tròn nửa lên mỗi hóa đơn bằng (net × bps + 5000) chia nguyên 10000. VAT điều chỉnh lấy chênh lệch thuế trước và sau giảm để tổng không lệch do làm tròn. Không dùng cho kê khai thuế.
- Hóa đơn void được loại toàn kỳ. Sổ cũ không có ngày hủy. Khi chưa khóa, thay đổi trạng thái void có thể ảnh hưởng báo cáo cũ. Chưa có ghi nhận doanh thu theo hợp đồng.
- refunds nối payment_id và credit_notes nối invoice_id. Tổng tiền hoàn bị giới hạn bởi khoản thu, tổng điều chỉnh bởi giá trị gốc. Các sai lệch ngày, tiền hoặc tham chiếu làm dừng báo cáo. V1 kiểm tra toàn sổ nên lỗi ở kỳ khác cũng có thể chặn báo cáo.
- Phải thu ròng cuối kỳ bằng phải thu ròng đầu kỳ cộng tổng sau điều chỉnh gồm VAT trừ thực thu ròng. Tách số dư có của khách trước khi cộng. V1 chưa bù trừ chéo hóa đơn.
- lead_status_history là view dựng lại mốc tạo, xác nhận, thắng và ngày mất trong loss_dates. Thiếu ngày mất ghi unknown, vẫn tính vào mẫu số. Chưa hỗ trợ mở lại lead hoặc thay đổi người phụ trách theo thời gian.

## Khóa kỳ trong bản thử nghiệm

Dùng database riêng để thử. Lệnh sau khóa **tất cả ngày đến hết tháng đã chọn** và lưu JSON tại closed_periods. Không có lệnh mở khóa.

```bash
python3 demo_business/db_v1.py --dest lock-test.sqlite3
python3 demo_business/run_report.py --db lock-test.sqlite3 --month 2026-11 --close
```

Trigger chặn ghi lùi kỳ, sửa hoặc xóa các dòng đã khóa. Khóa cả dòng lead tạo từ trước ngày chốt có thể cản việc cập nhật deal về sau. Dùng bảng sự kiện chỉ ghi thêm trước khi triển khai thật. Chủ sở hữu tệp SQLite vẫn có thể sửa schema. Đây là kiểm soát cho demo, chưa thay thế quyền truy cập, nhật ký chống sửa hoặc phê duyệt.

## Import và mở rộng

```bash
python3 demo_business/import_crm_csv.py demo_business/company_v1.sqlite3 demo_business/imports/leads_example.csv
python3 app.py --data-dir demo_business/rag --train-file demo_business/rag/train.json --train
python3 app.py --data-dir demo_business/rag "Tỷ lệ thắng cohort là gì"
```

CSV nhận tám cột trong tệp mẫu, chỉ thêm mới, kiểm tra mốc ngày và rollback toàn bộ khi lỗi. Nguồn dữ liệu mở được nạp riêng bằng campaigns.py. Không gộp ngân hàng với An Phú. Các file lịch sử report_2026-11.md ở máy cũ dùng định nghĩa trước V1. Dùng báo cáo V1 có ngày chốt để so sánh.
