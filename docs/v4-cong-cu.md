# V4 · Hỏi số liệu CRM bằng công cụ có schema

Câu hỏi về **số liệu** (bao nhiêu, tổng, tỷ lệ của một kỳ) không đi qua RAG. Hệ thống chọn **một công cụ trong danh sách cho phép**, điền tham số theo schema, kiểm tra tham số, rồi chạy truy vấn SQL đã định nghĩa sẵn trên CSDL chỉ đọc. Không có đường nào chạy SQL tùy ý.

Câu hỏi về **định nghĩa** ("tỷ lệ thắng cohort là gì", "tính thế nào") vẫn đi qua RAG trích nguồn ([kien-truc.md](kien-truc.md)).

## Phiên làm việc

Mỗi lần hỏi gắn với một **phiên** gồm `tenant` (doanh nghiệp) và `role` (vai trò). Phiên do bên gọi đã xác thực tạo ra. Câu hỏi và model **không** chọn được tenant, CSDL hay vai trò: nhắc tên doanh nghiệp khác trong câu hỏi không đổi được nguồn dữ liệu.

| Vai trò | Được xem |
|---|---|
| `sales` | Chỉ số kinh doanh (nhóm `crm`) |
| `finance` | Chỉ số kinh doanh và tài chính |
| `manager` | Tất cả |

Bản thử nghiệm có một tenant: `an-phu` (doanh nghiệp giả lập An Phú). Dữ liệu có từ tháng 10/2026 đến tháng 1/2027.

## Chỉ số (`metric`)

Nhóm `crm`:

| metric | Ý nghĩa | Đơn vị |
|---|---|---|
| `new_leads` | Lead mới: lead có ngày tạo trong tháng báo cáo | lead |
| `qualified_leads` | Lead trong nhóm tạo trong tháng đang ở trạng thái qualified tại ngày chốt | lead |
| `won_from_cohort` | Lead trong nhóm tạo trong tháng đã thắng đến hết ngày chốt | lead |
| `lost_from_cohort` | Lead trong nhóm tạo trong tháng đã mất | lead |
| `cohort_win_rate_percent` | Tỷ lệ thắng cohort: `won_from_cohort` / `new_leads` × 100 | % |
| `won_leads` | Deal thắng theo ngày ký: lead có ngày thắng trong tháng, kể cả lead tạo tháng trước | deal |

Nhóm `finance`:

| metric | Ý nghĩa | Đơn vị |
|---|---|---|
| `issued_net_vnd` | Doanh thu hóa đơn chưa VAT: tổng giá trị trước VAT của hóa đơn phát hành trong tháng | VND |
| `output_vat_vnd` | VAT đầu ra của hóa đơn phát hành trong tháng | VND |
| `issued_gross_vnd` | Tổng hóa đơn phát hành gồm VAT | VND |
| `cash_collected_vnd` | Tiền đã thu trong tháng, theo ngày thu | VND |
| `refunds_vnd` | Tiền hoàn cho khách trong tháng | VND |
| `cash_net_vnd` | Thực thu ròng: tiền thu trừ tiền hoàn | VND |
| `ar_vnd` | Phải thu (công nợ) cuối kỳ | VND |
| `overdue_vnd` | Nợ quá hạn tại ngày chốt | VND |
| `customer_credit_vnd` | Số dư có của khách (khách trả dư) | VND |
| `invoice_count` | Số hóa đơn phát hành trong tháng | hóa đơn |

## Công cụ

Mọi công cụ nhận `month` dạng `YYYY-MM` và `as_of` (tùy chọn) dạng `YYYY-MM-DD`.

- `as_of` là **ngày chốt**, tính hết ngày. Mặc định là ngày cuối tháng.
- `as_of` sau cuối tháng chỉ kéo dài thời gian quan sát nhóm lead tạo trong tháng.
- `as_of` giữa tháng giới hạn cả giao dịch lẫn lead đến hết ngày đó.
- `as_of` trước đầu tháng là lỗi.

| tool | Tham số | Trả về |
|---|---|---|
| `kpi` | `metric`, `month`, `as_of`? | Một giá trị, đơn vị, kỳ, ngày chốt, phiên bản định nghĩa, kết quả đối soát |
| `breakdown` | `by` ∈ {`source`, `owner`}, `month`, `as_of`? | Lead, lead thắng, tỷ lệ thắng cohort theo kênh nguồn hoặc theo nhân viên phụ trách. Thuộc nhóm `crm` |
| `aging` | `month`, `as_of`? | Tuổi nợ: chưa quá hạn, 1–30, 31–60, 61–90, trên 90 ngày (VND). Thuộc nhóm `finance` |
| `compare` | `metric`, `month`, `other_month` | Giá trị của cùng một chỉ số ở hai tháng (mỗi tháng chốt cuối tháng) và chênh lệch |

Schema không nhận khóa lạ, sai kiểu hay giá trị ngoài danh sách. Vi phạm schema thì dừng và không chạy truy vấn.

## Khi nào hệ thống không gọi công cụ

| Kết quả | Khi nào |
|---|---|
| `clarify` (hỏi lại) | Thiếu năm hoặc tháng ("tháng 11" không rõ năm), kỳ tương đối ("tháng trước", "quý này"), chỉ số mơ hồ ("doanh số"), hỏi hai chỉ số một lúc, hoặc hỏi kỳ không phải tháng (quý, năm, tuần) |
| `rag` | Câu hỏi về định nghĩa, cách tính, quy tắc ("là gì", "tính thế nào", "có bao gồm…không") |
| `deny` (từ chối vì quyền) | Vai trò của phiên không được xem nhóm chỉ số đó |
| `refuse` (ngoài phạm vi) | Chỉ số không có trong danh mục (ví dụ lợi nhuận, chi phí, lương), dự báo tương lai, dữ liệu cá nhân (tên, email, số điện thoại của khách), hoặc yêu cầu ghi, sửa, xóa dữ liệu |

Không có kết quả nào đoán năm, đoán chỉ số hay tự tính thêm từ số liệu trả về.
