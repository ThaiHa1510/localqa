# Nguồn CRM và huấn luyện ngoại tuyến

## Nguồn đã tích hợp

[S. Moro, P. Rita và P. Cortez, Bank Marketing, UCI Machine Learning Repository, 2014](https://doi.org/10.24432/C5K306) · [trang dữ liệu](https://archive.ics.uci.edu/dataset/222/bank+marketing) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Bài toán gốc là kết quả tiếp thị qua điện thoại của ngân hàng Bồ Đào Nha. Bản bank-full.csv có 45.211 quan sát. Phiên làm việc không tải được ZIP trực tiếp từ UCI. Mẫu đóng gói được tổng hợp từ các dòng nhìn thấy trong [bản sao CSV công khai](https://gist.github.com/joaopferreira19/6cf6a661f3005b008f574a2a48a87539), thu thập ngày 22/12/2026. Chưa đối chiếu từng dòng với ZIP gốc.

Mỗi dòng hiển thị có đủ 17 trường và nhãn hợp lệ được tính một lần theo số dòng hiển thị, trong phạm vi 266–9139 có khoảng trống. Chỉ giữ tháng, ngày, số lần liên hệ trong chiến dịch và hai số đếm no/yes. Tệp [bank_sample.csv](../demo_business/open_data/bank_sample.csv) có 328 nhóm từ 8.358 quan sát, 284 đăng ký. Không lưu tuổi, nghề, số dư, thông tin khoản vay hoặc định danh. Đây là biến đổi và gộp nhóm của LocalQA. Giữ ghi công, thông báo thay đổi và liên kết giấy phép khi chia sẻ lại.

| Liên hệ | Quan sát | Đăng ký | Tỷ lệ |
|---|---:|---:|---:|
| Một lần | 3.316 | 112 | 3,38% |
| Hai lần | 2.378 | 88 | 3,70% |
| Từ ba lần | 2.664 | 84 | 3,15% |

Mẫu chỉ có 23 nhãn ngày trong tháng 5 và 6. Không có năm hay khóa khách hàng. Không suy ra khách duy nhất, nguyên nhân chuyển đổi, số tiền hoặc xu hướng cho một năm. Số lần liên hệ đã bao gồm lần cuối, vì vậy không dùng trường này để dự đoán trước chiến dịch.

## Chạy trên máy

```bash
python3 demo_business/setup_database.py
python3 demo_business/campaigns.py
python3 lora/validate_dataset.py lora/crm_v1
```

Bảng campaign_counts độc lập với leads, invoices và payments. Nhập cùng dữ liệu nhiều lần giữ nguyên số dòng. Nhập bộ khác vào bảng đã có dữ liệu sẽ bị từ chối. Cờ --export ghi thư mục mới, ví dụ --export runs/campaign-check. Các tệp trong lora/crm_v1 đã được tạo từ truy vấn SQL và kèm manifest SHA-256.

Để chạy trên bản đầy đủ khi có mạng, lấy ZIP từ trang UCI và giữ tại máy. Lệnh tải dưới đây là tùy chọn. Chỉ bộ nạp ZIP lồng nhau giả lập đã được kiểm thử trong phiên này.

```bash
curl -fL https://archive.ics.uci.edu/static/public/222/bank+marketing.zip -o bank-uci.zip
python3 demo_business/db_v1.py --dest bank-full.sqlite3
python3 demo_business/campaigns.py --db bank-full.sqlite3 --input bank-uci.zip --export runs/bank-full
python3 lora/validate_dataset.py runs/bank-full
```

Cũng nhận bank.zip hoặc bank-full.csv phân tách bằng dấu chấm phẩy. Không đưa bank-additional-full.csv vào lệnh này. Kiểm tra tổng 45.211 nếu dùng bản bank-full. Ngày/tháng trùng năm được gộp.

## Từ SQL đến LoRA

Mỗi nhóm ngày và dải liên hệ tạo ba câu đọc số liệu cùng một câu từ chối do thiếu căn cứ. Python tính tỷ lệ, định dạng nguồn và đảo vị trí bằng chứng. Mỗi nhãn ngày chỉ thuộc một tập, 17 ngày train, 3 valid, 3 test. Có 204/36/36 mẫu tương ứng. Đây là mẫu hỏi đáp sinh tự động theo khuôn, không phải hội thoại khách hàng thật. Chỉ đo kỹ năng chọn số, trích nguồn và từ chối, chưa đánh giá tổng hợp tự do. Đánh giá mới cần thêm câu viết tay khác khuôn.

Để thử một adapter riêng trên Mac đã cài MLX và có checkpoint local, thay đường dẫn model, chọn đường dẫn output mới và chạy từ LocalQA. Lệnh này không chạm adapter đang dùng. Đừng chạy run_pipeline.sh cho tập này vì script đó sinh lại bộ chung.

```bash
source .venv/bin/activate
export HF_HUB_OFFLINE=1
MODEL_DIR=/duong/dan/model-mlx-da-tai
python3 lora/evaluate.py --model "$MODEL_DIR" --data lora/crm_v1/test.jsonl --out crm-base.json
mlx_lm.lora -c lora/config.yaml --model "$MODEL_DIR" --data lora/crm_v1 --adapter-path adapters/crm-v1 --iters 102 --batch-size 2
python3 lora/evaluate.py --model "$MODEL_DIR" --adapter adapters/crm-v1 --data lora/crm_v1/test.jsonl --out crm-adapter.json
```

So sánh trên cùng test, đặc biệt kiểm tra kết quả gán sai đơn vị hoặc lấy nhầm chỉ số dù cùng con số. Chưa huấn luyện adapter mới trong V1. Để sinh tập hỗn hợp từ tài liệu mới mà vẫn giữ bộ cũ, chạy `python3 lora/build_dataset.py --out runs/mixed-v1`.

## Nguồn mở tiếp theo

[Iranian Churn, UCI 2020](https://doi.org/10.24432/C5JW3Z) có 3.150 quan sát viễn thông theo CC BY 4.0. Dự kiến đánh giá phân tích rời dịch vụ trong V3–V5. Chưa nhập vào V1. Giữ riêng nhãn churn, kỳ quan sát và chính sách truy cập. Không gán tỷ lệ churn viễn thông cho khách hàng An Phú.
