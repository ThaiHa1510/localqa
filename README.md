# LocalQA · Hỏi đáp và báo cáo CRM nội bộ

**Bản chạy hiện tại · [RAG V3, tìm kiếm kết hợp và API cục bộ](docs/rag-v3.md)**  
Sau khi kích hoạt môi trường Processor, chạy `python evaluate_v3.py` để thử 24 câu trên dữ liệu giả lập. Lệnh `python processor.py ask` dùng hai nhánh tìm kiếm độc lập. Tùy chọn `--ollama Qwen:latest` yêu cầu model chọn và trích nguồn đã kiểm tra. Luồng `search --lsa` của V2 vẫn hoạt động.

**Học qua code** · [LoRA – tinh chỉnh LLM cho CRM](docs/lora-tinh-chinh-llm.md) · [Nâng cấp Semantic Search và RAG](docs/semantic-search-rag.md)

Nếu tìm thiếu tài liệu, bắt đầu với bài Semantic Search. Nếu đã có đúng nguồn nhưng model vẫn chọn sai chỉ số, đọc bài LoRA. Hai bài phân biệt chức năng có sẵn với phương án nâng cấp.

**Processor V2** · [Từ token đến embedding, nhập chứng từ và tìm kiếm có phân quyền](docs/processor-production.md). Chạy `python processor.py demo` sau khi cài `processor-requirements.txt`. Kho SQLite V2 tách biệt với kho văn bản của `app.py`.

**Mới đọc code?** Mở [Hướng dẫn đọc source](docs/gioi-thieu-source.md) để lần theo một câu hỏi, một báo cáo SQL và một mẫu huấn luyện. Chạy `python3 accept_v1.py` để kiểm tra cả dự án ngoại tuyến.

**CRM V1** · [Cài đặt và quy tắc](docs/crm-v1.md) · [Dữ liệu mở và MLX](docs/nguon-crm.md) · [Roadmap và ưu tiên](docs/roadmap.md) · [Tiêu chí nghiệm thu](docs/nghiem-thu.md)

LocalQA trả lời câu hỏi bằng cách **trích nguyên văn** một dòng trong tài liệu nội bộ, kèm tên tệp và số dòng. Khi không tìm thấy căn cứ, nó nói "Chưa đủ bằng chứng". Khi các nguồn ghi số liệu khác nhau, nó chỉ ra vị trí để người dùng tự đối chiếu, không tự chọn một bên. Phần lõi chỉ cần Python 3.10+ và không phải cài gói nào.

```
câu hỏi ─► processor ─► research ─► (Qwen/Ollama, tùy chọn) ─► audit ─► câu trả lời có nguồn
           tách dòng     xếp hạng         chọn đoạn                  kiểm tra, từ chối
                         + học từ train.json                         hoặc trích nguyên văn
```

Sen và An Phú là dữ liệu giả lập. Kho ceramic tổng hợp báo cáo NASA NTRS. Mẫu Bank Marketing được gộp từ một phần bản sao CSV công khai. Xem [nguồn và giới hạn dữ liệu](docs/nguon-crm.md).

## Bắt đầu nhanh

```bash
cd đường/dẫn/tới/LocalQA

python3 app.py "Sen giữ backup bao lâu"        # chưa huấn luyện: từ chối ("backup" không có trong nguồn)
python3 app.py --train                          # học từ train.json
python3 app.py "Sen giữ backup bao lâu"        # [demo.md:1] ... 30 ngày.
python3 app.py "Doanh thu Sen bao nhiêu"       # Chưa đủ bằng chứng
python3 app.py "Giới hạn dung lượng tệp tải lên của Sen"   # báo hai nguồn mâu thuẫn
python3 app.py                                  # chế độ hội thoại, Enter trống để thoát

python3 -m unittest -v test_local test_v4       # kiểm thử V1, V4
python3 -m unittest discover -s demo_business  # kiểm thử CRM demo
python3 -m unittest discover -s tests_processor # kiểm thử Processor V2 (cần .venv-processor)
python3 accept_v1.py                            # cổng chấp nhận (gồm tất cả, như CI)
python3 evaluate_rag.py                         # đo chất lượng trước và sau huấn luyện
```

## Bản đồ dự án

| Đường dẫn | Vai trò |
|---|---|
| [app.py](app.py) | Giao diện dòng lệnh: nạp kho, huấn luyện, hỏi đáp, gọi Ollama nếu có `--model` |
| [semantic.py](semantic.py) | Bước dự phòng ngữ nghĩa khi V1 từ chối (`--semantic`): E5 + Qwen/LoRA, vẫn trích nguyên văn |
| [processor.py](processor.py) | Đọc `.md`/`.txt`, tách mỗi dòng thành một đoạn, tách từ, danh sách từ dừng |
| [research.py](research.py) | Xếp hạng đoạn (độ phủ từ khóa có trọng số IDF) và perceptron học từ mẫu |
| [audit.py](audit.py) | Kiểm tra mã trích dẫn, phát hiện mâu thuẫn số liệu, cảnh báo nguồn chỉ nêu khả năng |
| [evaluate_rag.py](evaluate_rag.py) | Đánh giá trên tập câu hỏi giữ riêng `eval/rag_eval.json` |
| [compare_retrievers.py](compare_retrievers.py) | So sánh retriever V1 và V3 (`rag/`) trên cùng câu hỏi, cùng cách chấm |
| [experiments/](experiments/r6_e5_du_phong/README.md) | Thí nghiệm chưa vào ứng dụng (R6: E5 làm bước dự phòng khi V1 từ chối) |
| [web_research.py](web_research.py) | Thu thập bằng chứng web công khai (tôn trọng robots.txt) để con người duyệt |
| [data/](data/) | Kho tài liệu mặc định |
| [train.json](train.json) | Mẫu hỏi đáp đã duyệt dùng để huấn luyện retriever |
| [eval/](eval/) | Câu hỏi đánh giá, **không** dùng để huấn luyện |
| [lora/](lora/) | Tinh chỉnh LoRA cho model local (MLX, Apple Silicon) |
| [demo_business/](demo_business/) | CRM giả lập trên SQLite: báo cáo chính xác và kho RAG nghiệp vụ |
| [crm_tools.py](crm_tools.py) · [crm_router.py](crm_router.py) | V4: danh mục công cụ số liệu có schema, phiên tenant/vai trò, định tuyến câu hỏi |
| [crm_ask.py](crm_ask.py) · [evaluate_tools.py](evaluate_tools.py) | Hỏi số liệu CRM trên dòng lệnh · đo định tuyến và chọn công cụ |
| [crm_auth.py](crm_auth.py) · [crm_tenants.py](crm_tenants.py) · [tenants/](tenants/) | Token phiên (lưu hash) · tạo CSDL từng tenant giả lập |
| [crm_semantic.py](crm_semantic.py) | V4 `--semantic`: E5 + Qwen đề xuất chỉ số khi từ điển không khớp |
| [crm_log.py](crm_log.py) | V4 nhật ký truy vấn (một dòng JSON mỗi câu, không chứa token hay số liệu) |
| [docs/](docs/) | Tài liệu chi tiết |

## Tài liệu

- [docs/kien-truc.md](docs/kien-truc.md): cách từng bước hoạt động, thuật toán, ngưỡng và giới hạn đã biết.
- [docs/du-lieu.md](docs/du-lieu.md): cách viết tài liệu nguồn, `train.json` và tập đánh giá, kèm danh sách kiểm tra trước khi nạp.
- [docs/danh-gia.md](docs/danh-gia.md): cách đo chất lượng RAG và LoRA, ý nghĩa từng chỉ số, kết quả hiện tại.
- [docs/thuat-ngu-va-kien-truc.md](docs/thuat-ngu-va-kien-truc.md): **đọc đầu tiên** nếu mới vào dự án. RAG là gì và vì sao cần, LLM, LoRA và các cách tinh chỉnh model, sơ đồ kiến trúc, vai trò từng tệp, bảng thuật ngữ.
- [docs/lich-su-phat-trien.md](docs/lich-su-phat-trien.md): tổng quan R0–R14 (nội dung, thành quả, hạn chế từng vòng) và nhật ký chi tiết, ảnh chụp, cách rollback bằng `history.py`.
- [docs/v4-cong-cu.md](docs/v4-cong-cu.md): đặc tả V4, gồm phiên và vai trò, danh mục chỉ số, công cụ, khi nào hỏi lại, chuyển RAG hoặc từ chối.
- [lora/README.md](lora/README.md): huấn luyện, đánh giá và đóng gói adapter LoRA.
- [demo_business/](demo_business/): xem mục CRM bên dưới.

## Dùng với tài liệu của bạn

1. Chuyển các tệp mẫu `data/demo.md`, `data/sen_*.md` ra khỏi `data/` (hoặc tạo thư mục kho riêng rồi truyền `--data-dir`).
2. Chép tài liệu `.md`/`.txt` UTF-8 vào kho. Thư mục con cũng được đọc. **Mỗi dòng là một thông tin đầy đủ** (chủ thể, đơn vị, thời điểm), tối đa 1.500 ký tự. Xem [docs/du-lieu.md](docs/du-lieu.md).
3. Viết `train.json` gồm các câu hỏi đã duyệt, trỏ tới dòng trả lời đúng. Giữ riêng một nhóm câu khác trong `eval/` để đánh giá.
4. Chạy `python3 app.py --train`, sau đó `python3 evaluate_rag.py`.
5. Tùy chọn: thêm `scopes.json` vào thư mục kho, liệt kê các nhóm đối tượng loại trừ nhau của miền, ví dụ `[["lead", "khách hàng", "hóa đơn"]]`. Khi câu hỏi nêu một đối tượng mà dòng nguồn nói về đối tượng khác cùng nhóm, hệ thống sẽ từ chối. Nhóm kỳ (tuần/tháng/quý/năm) đã có sẵn. Mẫu: [demo_business/rag/scopes.json](demo_business/rag/scopes.json).

Mỗi lần sửa tài liệu phải chạy lại `--train`. Trọng số gắn với nội dung từng dòng, nên khi nguồn thay đổi, ứng dụng sẽ bỏ qua trọng số cũ và báo cho bạn.

```bash
python3 app.py --data-dir ~/kho_cua_toi --train-file ~/kho_cua_toi_train.json --train
python3 app.py --data-dir ~/kho_cua_toi "Câu hỏi"
```

## Dùng Qwen qua Ollama (tùy chọn)

```bash
ollama list
python3 app.py --model qwen2.5:3b "Sen lưu bản sao lưu bao lâu"
```

Ứng dụng gửi câu hỏi và tối đa 5 đoạn ứng viên tới Ollama **trên máy** (`127.0.0.1:11434`). Model chỉ được chọn mã đoạn, không được viết câu trả lời. Sau đó audit vẫn đọc lại nguồn rồi mới trích nguyên văn. Nếu Ollama lỗi, hãy chạy lại mà không có `--model`. Với tài liệu riêng tư, chỉ dùng model chạy local.

## Dự phòng ngữ nghĩa: `--semantic` (tùy chọn, tắt mặc định)

Khi câu hỏi không khớp từ khóa (từ mượn, văn nói), V1 từ chối. `--semantic` cho thêm một bước dự phòng: E5 tìm 3 đoạn gần nghĩa nhất, Qwen + adapter LoRA chọn đoạn, model gốc kiểm chứng lại, rồi audit trích **nguyên văn** dòng nguồn. Câu trả lời theo đường này luôn kèm dòng "Lưu ý: đoạn này được tìm theo ngữ nghĩa…".

```bash
# một lần, cần mạng: Python 3.12 trên Apple Silicon, khoảng 470 MB model E5 và PyTorch
uv venv --python 3.12 .venv-rag && uv pip install --python .venv-rag/bin/python -r semantic-requirements.txt
# tải E5 vào models/multilingual-e5-small: xem docs/danh-gia.md
.venv-rag/bin/python app.py "Ticket gấp thì bao lâu bên support trả lời" --semantic models/multilingual-e5-small
# [sen_handbook.md:11] … phản hồi yêu cầu khẩn cấp trong vòng 4 giờ làm việc.
# Lưu ý: đoạn này được tìm theo ngữ nghĩa …
```

Trên lô câu niêm phong R6, bước này nâng số câu tìm đúng từ 4/33 lên 17/33, nhưng thêm 2 câu sai trên 52 câu, đều ở kho CRM: 1 câu trả nhầm dòng (đúng chủ đề nhưng không trả lời điều được hỏi) và 1 câu trả lời khi phải từ chối. **Luôn đọc lại câu trả lời có dòng Lưu ý.** Cần thêm `adapters/localqa-v2` (xem phần LoRA) và model `mlx-community/Qwen3-4B-Instruct-2507-4bit` trong cache Hugging Face. Ứng dụng chạy offline, không tải gì.

## Thu thập bằng chứng web

```bash
python3 web_research.py https://ntrs.nasa.gov/citations/19850009845
```

Chỉ thu thập HTTPS công khai khi robots.txt cho phép: không đăng nhập, không vượt paywall, tối đa 1,5 MB mỗi URL, chờ 2 giây giữa các trang. Mỗi trang được lưu vào `evidence/` kèm URL, thời điểm UTC và SHA-256. **Không** đưa thẳng vào `data/`: con người đọc, chia thành từng dòng có ghi nguồn, rồi mới nạp vào kho.

## LoRA

LoRA dạy model *cách* trả lời: chọn đúng nguồn, ghi `[1]`, từ chối khi thiếu căn cứ, bỏ qua chỉ thị chèn trong nguồn, báo mâu thuẫn. Nó **không** dùng để nạp kiến thức. Số liệu và dữ kiện vẫn nằm trong RAG và phải qua audit.

```bash
python3 lora/build_dataset.py && python3 lora/validate_dataset.py
bash lora/run_pipeline.sh            # cần môi trường MLX, xem lora/README.md
```

## CRM giả lập: demo_business/

SQLite gồm khách hàng, lead, hóa đơn và thanh toán. Tiền lưu bằng số nguyên VND, không dùng float. Báo cáo do SQL tính trực tiếp, không qua LLM. Đây không phải dữ liệu thật hay công thức kê khai thuế.

```bash
cd demo_business
python3 setup_database.py
python3 campaigns.py
python3 run_report.py --month 2026-11
python3 -m unittest discover -v
# Chỉ import nếu LED-011 chưa có trong database
# python3 import_crm_csv.py company_v1.sqlite3 imports/leads_example.csv
cd ..

python3 app.py --data-dir demo_business/rag --train-file demo_business/rag/train.json --train
python3 app.py --data-dir demo_business/rag "Tỷ lệ thắng cohort là gì"
python3 evaluate_rag.py --data-dir demo_business/rag \
    --train-file demo_business/rag/train.json --eval-file demo_business/rag/eval.json
```

### Hỏi số liệu bằng câu tiếng Việt (V4, thử nghiệm)

```bash
python3 crm_tenants.py setup                     # tạo CSDL An Phú và Hòa Lạc nếu chưa có
mkdir -p ~/.localqa && python3 crm_auth.py issue --tenant an-phu --role sales > ~/.localqa/sales.crm-token
python3 crm_ask.py --token-file ~/.localqa/sales.crm-token "Tháng 11/2026 có bao nhiêu lead mới"
python3 crm_ask.py --token-file ~/.localqa/sales.crm-token "Tỷ lệ thắng cohort là gì"   # chuyển sang RAG
python3 crm_auth.py list                          # id, tenant, vai trò, hạn; không hiện token
# tùy chọn: đề xuất chỉ số khi từ điển không khớp (E5 + Qwen, cần .venv-rag), câu trả lời kèm "Hiểu câu hỏi là: …"
.venv-rag/bin/python crm_ask.py --semantic models/multilingual-e5-small --token-file ~/.localqa/sales.crm-token \
    "Tháng 11/2026 khách thanh toán cho mình tổng cộng bao nhiêu"
python3 evaluate_tools.py --eval-file eval/tools_dev.json --strict
```

Câu hỏi chỉ được trả lời qua 4 công cụ có schema, gọi các SQL định sẵn trong `metrics_v1.py`. Không có đường chạy SQL tùy ý. Phiên (tenant, vai trò) lấy từ token do `crm_auth.py` cấp. Máy chủ chỉ lưu hash của token. Câu hỏi về doanh nghiệp khác bị từ chối; tự nhận quyền không có tác dụng; vai trò `sales` không xem được số tài chính. Thiếu năm, kỳ tương đối hoặc chỉ số mơ hồ thì hệ thống hỏi lại, không đoán. Câu còn chi tiết mà từ điển không giải thích được ("trung bình", "thực tế", "cơ cấu"…) cũng được hỏi lại, thay vì trả số của một chỉ số gần giống. Câu hỏi một đại lượng không có trong danh mục (trung bình, thời gian, trạng thái hiện tại, hóa đơn hủy, giá trị hợp đồng…) bị từ chối (R13). Với `--semantic`, trên lô niêm phong R13 hệ thống trả lời đúng 20/23 câu cần công cụ và không có câu nguy hiểm; vẫn nên đọc lại dòng "Hiểu câu hỏi là". Mỗi câu hỏi ghi một dòng vào `tenants/crm_queries.jsonl` (tắt bằng `--no-log`). Ngày chốt thiếu năm ("đến 15/12") thì hỏi lại; token không nhận trên dòng lệnh (R14). Xem [docs/v4-cong-cu.md](docs/v4-cong-cu.md).

Tháng 11/2026 phải ra đúng: 5 lead mới, doanh thu chưa VAT 350.000.000 VND, VAT đầu ra mô phỏng 35.000.000 VND, tiền đã thu 132.000.000 VND. Định nghĩa từng chỉ số nằm trong [demo_business/rag/metric_definitions.md](demo_business/rag/metric_definitions.md).

## Giới hạn cần biết

- Retriever mặc định dựa trên từ khóa và trọng số học được, không hiểu ngữ nghĩa. Nó bỏ lỡ cách hỏi dùng từ đồng nghĩa chưa có trong `train.json`. Khi đó hãy thêm mẫu, hoặc bật `--semantic` và chấp nhận phải kiểm tra lại câu trả lời có cảnh báo.
- Mỗi câu hỏi quét toàn bộ kho, phù hợp với kho cỡ vài nghìn dòng.
- Phát hiện mâu thuẫn chỉ so chuỗi chữ số. Nó có thể cảnh báo nhầm khi các nguồn ghi ngày khác nhau, và bỏ sót mâu thuẫn viết bằng chữ hoặc khác đơn vị.
- Trích đúng nguyên văn vẫn có thể sai ngữ cảnh nếu nguồn sai. Chỉ nạp nguồn tin cậy.
- Không đưa dữ liệu riêng, `.localqa_weights.json`, adapter hay `evidence/` lên Git (đã có [.gitignore](.gitignore)).
