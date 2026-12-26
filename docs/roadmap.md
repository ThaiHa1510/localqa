# Roadmap LocalQA · Từ V1 đến pilot nội bộ

**Cập nhật V3** · [Bản RAG chạy cục bộ](rag-v3.md) đã có tìm kiếm từ khóa và vector độc lập, RRF, trích nguồn qua Qwen, API chỉ đọc với khóa gắn tenant và vai trò, cùng bộ đo hồi quy. Tên bản phát hành và các mốc hạ tầng bên dưới được theo dõi riêng. Chuyển PostgreSQL, lịch sử sự kiện và phục hồi sau sự cố vẫn còn trong kế hoạch.

**Cập nhật 2026-12-26 (R5–R14)**
- **V3: phần kiểm chứng E5 và câu hỏi độc lập đã làm** (R5–R9). E5 xếp đúng đoạn lên đầu 14/14 câu độc lập. Nhưng đường `rag/` của V3 **chưa đạt**: ngưỡng 0,82 cho lọt gần hết đoạn, và `conflict()` báo mâu thuẫn nhầm.
- Thay vào đó, E5 được dùng làm **đường dự phòng** cho retriever V1 (`app.py --semantic`, có cổng R8/R9). Trên lô niêm phong R9: tìm đúng 19/31 câu, so với 6/31 của V1.
- **V4 đã bắt đầu** (R10–R14): công cụ có schema, phiên lấy từ token, hai tenant tách CSDL, cổng phần dư, đề xuất chỉ số theo ngữ nghĩa bật bằng `--semantic`, chặn đại lượng ngoài danh mục và nhật ký truy vấn. Xem [v4-cong-cu.md](v4-cong-cu.md).
- Chi tiết từng vòng: [lich-su-phat-trien.md](lich-su-phat-trien.md).

Mục tiêu là cho phép nhân viên hỏi bằng tiếng Việt, truy xuất chỉ số theo đúng quyền, kiểm tra và đối chiếu từng kết quả ngay trong hạ tầng của doanh nghiệp. Phạm vi V1 là thử nghiệm một công ty, chạy CLI. Ước lượng cho một kỹ sư toàn thời gian làm pilot và cần điều chỉnh sau khi khảo sát nguồn thật.

| Mốc | Ước lượng ban đầu | Sản phẩm bàn giao | Điều kiện chuyển bước |
|---|---|---|---|
| V1 · Đã triển khai | 1–2 tuần | SQLite, quy tắc ngày chốt, đối soát, RAG nghiệp vụ, dữ liệu mở, tải thử | [Bộ nghiệm thu](nghiem-thu.md) chạy lại được |
| V2 · Đã có API thử nghiệm | 2 tuần | Hoàn thiện PostgreSQL, migration, lịch sử sự kiện, phân quyền và chính sách lưu log | Hai doanh nghiệp thử nghiệm tách biệt, test quyền và phục hồi thành công |
| V3 · Đã kiểm chứng E5, chưa đạt điều kiện | 2 tuần | Đã có ingestion, duyệt, phiên bản, tìm kiếm và RRF.<br>Đã đo E5 trên câu độc lập (R5.1): xếp đúng đầu 14/14. Đường `rag/` chưa đạt (ngưỡng 0,82, `conflict()` báo nhầm).<br>Đường thay thế là V1 + `--semantic` (R6–R9). Lô niêm phong R9: tìm đúng 19/31, từ chối đúng 16/18. Còn nhầm khi câu hỏi diễn đạt khác hẳn tài liệu, và chưa phát hiện được mâu thuẫn trong trường hợp đó | Đủ Recall@5 và nguồn đúng phiên bản trên câu hỏi độc lập. **Chưa đạt:** chưa đo Recall@5 và phiên bản nguồn trên lô niêm phong; vẫn còn câu nguy hiểm khi bật `--semantic` |
| V4 · Đã bắt đầu (R10) | 2–3 tuần | Điều phối ý định, danh sách tool SQL, tham số có schema và kiểm chứng JSON.<br>Đã có: 4 công cụ, 16 chỉ số, `validate`/`authorize`, phiên tenant và vai trò, định tuyến tất định, `evaluate_tools.py`.<br>R11: phiên từ token (chỉ lưu hash, có hạn, thu hồi được), tenant thứ hai Hòa Lạc, router biết tenant của phiên.<br>Lô niêm phong R10: 0 nguy hiểm, công cụ 20/24. Lô R11 (50 câu, hai tenant): 0 nguy hiểm, công cụ 22/25, ngày chốt 5/6, RAG 5/5, chặn quyền 6/6.<br>R12: lô nhắm vào cách gọi khác (46 câu). Code R11 có 6 câu nguy hiểm; R12 mặc định còn 1 câu (chỉ trả lời 1/25), `--semantic` còn 2 câu (trả lời 13/25).<br>R13: cổng ngoài danh mục chạy trước `--semantic`, từ đồng nghĩa, nhật ký truy vấn (`crm_log.py`). Lô R13 (50 câu): **0 nguy hiểm** ở cả hai chế độ, công cụ 18/23 (mặc định) và 20/23 (`--semantic`), từ chối 14/15.<br>R14 (sau kiểm chứng R0–R13): sửa lộ token qua dòng lệnh, hạn token, ngày chốt thiếu năm và "mùng/mồng". Lô R14 (49 câu): 0 nguy hiểm, công cụ 24/25, ngày chốt 12/12.<br>Còn thiếu: HTTP API, xoay vòng và công cụ đọc nhật ký | Không thực thi SQL tùy ý (**đạt**: chỉ chạy SQL định sẵn). Đạt tỷ lệ chọn tool và ngày chốt (**chưa có ngưỡng**; lô R11: 88% và 5/6; lô R12 khó hơn: 52% với `--semantic`, ngày chốt 0/5; lô R13: 78% mặc định, 87% `--semantic`, ngày chốt 4/6; lô R14: 96%, ngày chốt 12/12) |
| V5 | 2–3 tuần | Đo Qwen gốc, thử adapter CRM, quản lý phiên bản và rollback | Chỉ chuyển adapter khi thắng benchmark và không tăng lỗi số, quyền hoặc từ chối |
| V6 | 2–3 tuần | Giao diện, giám sát, kiểm thử tải đồng thời và triển khai pilot | Kiểm chứng mạng nội bộ, tốc độ, khôi phục và phê duyệt nghiệp vụ |

## Backlog theo mức ưu tiên

### P0 · Trước khi đưa dữ liệu thật vào

1. **Tài chính và backend** thống nhất tên KPI, kỳ ghi nhận, quy trình hủy và làm tròn. Đối chiếu ít nhất hai tháng đã khóa với sổ đã duyệt. Phân biệt giá trị hóa đơn, doanh thu kế toán, tiền thu và số dư.
2. **Backend** chuyển trạng thái lead, đổi chủ sở hữu và void thành sự kiện có ngày hiệu lực. V1 khóa cả dòng, nên việc chốt tháng có thể cản cập nhật tương lai. Bảo đảm tái dựng được nợ và cohort tại mọi kỳ đã đóng.
3. **Backend và bảo mật** lấy tenant từ phiên đăng nhập (V4 đã có token phiên lưu dạng hash, ánh xạ tenant phía máy chủ, và test chéo hai tenant trên CSDL riêng ở R11; R13 có nhật ký truy vấn không chứa token hay số liệu; còn thiếu cache, export, xoay vòng log), lọc trước cả SQL và tìm tài liệu. Thử chéo tenant, vai trò, cache, export và log. Tài khoản báo cáo chỉ đọc. Giữ đường nhập web tách khỏi môi trường CRM.
4. **Vận hành** tách dữ liệu, bản sao lưu và log. Mã hóa, thử phục hồi, chặn kết nối ra ngoài khi chạy nội bộ, không đẩy prompt hay adapter riêng lên dịch vụ ngoài. Xác nhận bằng quan sát lưu lượng trong môi trường thử.
5. **QA** chạy accept_v1.py trên mỗi thay đổi (đã có CI trên Python 3.10 và 3.12, gồm cả lô niêm phong đã mở và `evaluate_tools.py`). Sai một đồng ở ca đã duyệt, truy cập ngoài quyền hoặc dữ liệu sai nguồn đều chặn phát hành.

### P1 · Sau khi đã kiểm soát dữ liệu

- Chuẩn hóa danh mục 30–50 chỉ số. Bắt đầu bằng lead mới, thắng cohort, deal theo ngày ký, hóa đơn thuần, tiền thu, nợ quá hạn. Mỗi chỉ số cần tên, đơn vị, khoảng thời gian, phiên bản, quyền và ví dụ đối chứng.
- Tách bước kiểm tra toàn sổ ra khỏi đường truy vấn nóng. Dùng lưu vết dữ liệu đã kiểm tra, số dư đầu kỳ và phép cộng dồn theo ngày. So khớp với V1 trước khi dùng cache. Khóa cache phải chứa tenant, quyền, kỳ, as_of và phiên bản nguồn.
- Xây bộ câu hỏi viết tay gồm phủ định, kỳ giao nhau, số giống nhau khác đơn vị, nguồn hết hiệu lực và tài liệu có chỉ thị lạ. Đo trước và sau thay đổi tìm kiếm. **Gần xong:** đã có các lô niêm phong R3, R4, R6, R8, R9, R10–R14, do agent `danh-gia-doc-lap` viết. Còn thiếu nhóm "nguồn hết hiệu lực".
- Triển khai API từ các hàm trong metrics_v1.py. Bắt đầu với monthly_report và đối chiếu hai kỳ. Gọi tool qua danh sách cho phép. Không để model chọn tenant hoặc kết nối database. **Đã bắt đầu ở R10:** `crm_tools.py` với công cụ `kpi` và `compare`. Chưa có API HTTP.

### P2 · Chỉ làm sau khi có số đo

- Thử LoRA riêng để giảm lỗi chọn chỉ số hoặc trình bày. Giữ baseline và kiểm thử độc lập. Nếu không cải thiện, giữ phiên bản đã duyệt.
- Bổ sung dashboard, báo cáo định kỳ, PDF và Excel có truy vết. Mọi hành động gửi ra ngoài cần quyền riêng.
- Đánh giá bài toán churn bằng dữ liệu tách miền. Cần tách thời gian quan sát, nhãn và nhóm khách hàng để tránh học từ tương lai.

## Cách quyết định phát hành

Chủ nghiệp vụ ký duyệt quy tắc. QA lưu phiên bản schema, hash tập kiểm thử, kết quả, thời gian chạy và lỗi còn mở. Vận hành giữ bản triển khai trước cùng kế hoạch rollback. Khi có sự cố, tắt phần sinh ngôn ngữ trước, tiếp tục xuất báo cáo SQL nếu dữ liệu và quyền vẫn vượt kiểm tra. Nếu đối soát sai, dừng xuất và điều tra từ chứng từ.
