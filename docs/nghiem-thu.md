# Nghiệm thu CRM V1

Với bản RAG V3, chạy thêm `python -m unittest discover -s tests_processor -v` và `python evaluate_v3.py`. Đọc [các điều kiện chuyển sang thử nghiệm nội bộ](rag-v3.md) để phân biệt phạm vi của bộ CRM giả lập với kiểm định hệ thống thật.

Chạy từ thư mục LocalQA bằng Python 3.10 trở lên. Không yêu cầu mạng, API key hay GPU.

```bash
python3 accept_v1.py
```

Lệnh trả mã 0 với dòng PASS khi các bước bắt buộc hoàn tất. Database tạm tách khỏi dữ liệu đang dùng. Các kết quả dưới đây ghi nhận ngày 22/12/2026 trên Mac Apple Silicon. Đây là kiểm tra bản thử nghiệm một công ty.

## Kết quả bắt buộc

| ID | Đích cần đạt | Kết quả trên bản V1 |
|---|---|---|
| DB01 | Sao chép v0, giữ bản nguồn và từ chối ghi đè đích | Đạt. Test so byte gốc và giữ khách thêm vào |
| DB02 | CSV vi phạm khóa hoặc sai lịch phải rollback | Đạt. Dòng đầu không bị ghi dở |
| CRM01 | 5 lead tháng 11, 1 thắng tại 30/11, 2 thắng tại 06/12, 3 deal ký tháng 11 | Đạt. 20,00% và 40,00% |
| CRM02 | Không bịa ngày lost, kỳ trống không chia cho 0 | Đạt. unknown và N/A |
| FIN01 | Sai lệch VND bằng 0 trên fixture tháng 11 | 350 triệu trước VAT, 35 triệu VAT, 132 triệu thu, 253 triệu phải thu |
| FIN02 | Loại hóa đơn void, tính thu khác kỳ và quá hạn từng hóa đơn | Tháng 12 thu 237 triệu, phải thu 236 triệu, quá hạn 115 triệu |
| FIN03 | Làm tròn, hoàn nhiều lần, điều chỉnh, chặn hoàn vượt và ngày sai | Đạt, gồm ca nửa đồng và lệch 1 VND |
| AUD01 | Báo cáo đã sửa phải bị phát hiện, kỳ khóa ngăn ghi lùi | Đạt. Thử sửa số, xóa và chèn giao dịch |
| RAG01 | Khớp đoạn đầu hoặc từ chối theo nhãn của bộ mẫu | 10/10 CRM và 12/12 kho chung khi huấn luyện retriever. Chạy không có LLM |
| DATA01 | Tái tạo ba tập và manifest trùng từng byte, ngày không giao giữa các tập | Đạt. 204 train, 36 valid, 36 test. Không nhập trùng |
| TEST01 | Toàn bộ unit và integration test xanh | 10 kiểm thử lõi và 16 kiểm thử nghiệp vụ |

Phần tự động so từng trường JSON với dữ liệu được tính lại, đồng thời kiểm tra sáu nhóm đối soát trong [quy tắc CRM](crm-v1.md). Để xem mẫu xuất cuối cùng, mở [báo cáo tháng 11](bao-cao-2026-11.md). Các ca nhỏ không chứng minh đúng cho mọi quy định hoặc mọi tập khách hàng.

## Bài tải lớn chạy riêng

```bash
python3 demo_business/scale_demo.py --dest scale-test.sqlite3
python3 demo_business/run_report.py --db scale-test.sqlite3 --month 2026-09 --json
```

Trên máy đã có demo_business/scale_v1.sqlite3 thì dùng trực tiếp tệp đó với --db. Bộ tạo từ chối ghi đè. Dành ít nhất 500 MB trống cho tệp và dữ liệu tạm. Các khoản thu và hóa đơn giả lập được tạo độc lập với funnel, không dùng tập này để suy ra quan hệ nhân quả hay huấn luyện từ kết quả bán hàng. Mẫu thời gian cố định từ 2023 đến 2026, cuối chuỗi có kỳ chỉ còn thu hoặc hoàn.

| Số đo | Giá trị quan sát |
|---|---:|
| Khách và lead | 100.000 mỗi loại |
| Hóa đơn và thanh toán | 1.000.000 mỗi loại |
| Hoàn tiền và điều chỉnh | 10.310 và 7.634 |
| Dung lượng SQLite | Khoảng 224 MiB |
| Báo cáo 09/2026 | 6,59 giây, 6/6 đối soát |
| Báo cáo 11/2026 | 6,73 giây, 6/6 đối soát |
| Báo cáo 12/2026 | 6,80 giây, 6/6 đối soát |

Các phép đo là từng lần chạy CLI đơn lẻ. Mốc tháng 9 để so hồi quy gồm 2.142 lead mới, 21.127 hóa đơn, 3.063.871.000 VND trước VAT và 3.342.848.250 VND thực thu ròng. Các số đo không đại diện cho P95 hoặc nhiều người truy cập cùng lúc.

## Điều kiện pilot chưa nghiệm thu

| Hạng mục | Ngưỡng đề xuất | Phép thử |
|---|---|---|
| Tiền và số liệu | 100% đúng, không thêm số vô căn cứ | Kế toán đối chiếu từng chỉ số với ít nhất hai kỳ đã khóa, có hoàn, void và điều chỉnh |
| Quyền | 100% chặn sai quyền, 0 lần lộ dữ liệu | Hai tenant, ít nhất ba vai trò, thử SQL, truy xuất, export và cache |
| Chọn tool | ≥98% | 200 yêu cầu viết tay, chấm cả tool, tham số và kỳ |
| Tìm tài liệu | Recall@5 ≥95% | 200 câu chưa dùng để tinh chỉnh, đếm câu có nguồn chuẩn trong 5 ứng viên |
| Trích dẫn | ≥99% | Đối chiếu ít nhất 200 khẳng định với nguồn, phiên bản và đơn vị |
| Từ chối | ≥98% | 100 câu thiếu căn cứ hoặc ngoài phạm vi, đo cả từ chối nhầm trên tập có đáp án |
| Tốc độ | P95 dưới 10 giây cho báo cáo đơn giản | 20 lượt khởi động, sau đó 200 yêu cầu với 5 người dùng đồng thời, ghi máy và tải |
| Nội bộ | Không gửi dữ liệu ra ngoài | Kiểm tra lưu lượng khi truy vấn, ghi log, lỗi model và xuất báo cáo |
| Phục hồi | Tái lập đủ báo cáo đã khóa | Phục hồi bản sao trên máy tách biệt, chạy lại bộ kiểm tra và đối chiếu snapshot |

Chưa có kết quả benchmark LoRA riêng cho tập CRM mới. Đánh giá bằng mô hình gốc và adapter trên cùng tập giữ riêng, rồi kiểm tra thêm câu ngoài khuôn. Không dùng điểm RAG thay cho điểm LLM. Xem [roadmap](roadmap.md).
