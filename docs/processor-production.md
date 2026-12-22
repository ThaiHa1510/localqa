# LocalQA · Từ chứng từ đến câu trả lời có nguồn

**Processor V2 · Hướng dẫn thực hành cho lập trình viên**  
Dữ liệu trong bài là dữ liệu giả lập. Mọi lệnh chạy từ thư mục `LocalQA/` có `processor.py`. Bản Markdown trong ZIP có liên kết tương đối tới từng tệp mã nguồn.

Câu hỏi xuyên suốt bài là **“Cho tôi biết công nợ quá hạn”**. Bạn sẽ nhìn thấy ba thứ khác nhau từ cùng một câu hỏi. Bộ tìm kiếm giữ bốn từ khóa, tokenizer của Qwen trả bảy ID, còn ví dụ embedding nén câu thành hai số. Cuối bài, bạn có thể kiểm tra vì sao nhân viên tài chính xem được hóa đơn HD-101 và người thuộc nhóm khác không xem được qua lệnh tìm kiếm.

## 1. Chạy thử trong vài phút

Nếu đang làm việc trong thư mục đã thiết lập trên máy Mac này, chạy `source .venv-processor/bin/activate` rồi chuyển đến lệnh `python processor.py demo`. Khi giải nén ZIP ở nơi khác, tạo môi trường riêng bằng Python 3.12. Không cài chồng lên môi trường MLX/LoRA của V1.

```bash
python3.12 -m venv .venv-processor
source .venv-processor/bin/activate
python -m pip install -r processor-requirements.txt
python processor.py demo
```

Cài lần đầu cần nguồn gói Python hoặc kho wheel nội bộ. Có thể chuẩn bị bằng `python -m pip download -r processor-requirements.txt -d wheels` trên máy cùng nền tảng và phiên bản Python, sau đó cài với `python -m pip install --no-index --find-links wheels -r processor-requirements.txt`. ZIP chỉ chứa mã, tài liệu và dữ liệu mẫu. Mô hình nhận dạng chữ nằm trong gói RapidOCR. Demo mặc định không cần Ollama, trọng số Qwen hay mạng.

### Thử nhập và tra cứu

```bash
python processor.py ingest examples/processor/cong-no.csv \
  --tenant sen --doc-id hoadon --roles finance
python processor.py search "Cho tôi biết công nợ quá hạn" --tenant sen --role finance
python processor.py search "Cho tôi biết công nợ quá hạn" --tenant sen --role sales
python processor.py history --tenant sen --doc-id hoadon
```

Với kho mới, lệnh nhập trả `version=1`, `state=ready`, `chunks=2`. Nhóm `finance` nhận đoạn sau.

> [hoadon@v1/CSV R2:1] Mã hóa đơn: HD-101 | Ngày lập: 2026-12-22 | Tổng tiền (VND): 1250000 VND | Email: [EMAIL] | Trạng thái: Công nợ quá hạn

Nhóm `sales` nhận “Chưa đủ bằng chứng hoặc mã nguồn trích dẫn không hợp lệ.” Hệ thống dùng chung thông báo này khi nguồn không tồn tại, không đủ liên quan hoặc nằm ngoài phạm vi đọc. `R2` chỉ bản ghi CSV thứ hai tính cả tiêu đề. `:1` là số thứ tự đoạn trong phiên bản đã nhập. Đây là **bản trích đã chuẩn hóa và che thông tin**, vì vậy hãy dùng vị trí nguồn để kiểm tra chứng từ gốc.

Kho mặc định là `processor.sqlite3` trong thư mục đang chạy. Để tách bài thực hành khỏi dữ liệu thật, thêm cùng tùy chọn `--db lab.sqlite3` vào từng lệnh nhập, tìm kiếm và duyệt. Không đưa bản gốc nhạy cảm vào `data/` của V1.

## 2. Kiến trúc và ranh giới của từng bước

```mermaid
flowchart TD
    I["Tệp đầu vào"] --> R{"Có lớp chữ đọc được?"}
    R -->|Có| T["Đọc đoạn, bảng hoặc trang"]
    R -->|Ảnh hoặc trang quét| O["OCR cục bộ"]
    T --> P["Che PII và chuẩn hóa"]
    O --> P
    P --> C["Chia đoạn và gắn vị trí"]
    C --> D{"Kiểm tra nội dung và quyền"}
    D -->|Không đổi| E["Giữ phiên bản hiện tại"]
    D -->|Có OCR| V["Chờ đối chiếu bản gốc"]
    D -->|Văn bản mới| S["Bản sẵn sàng trong SQLite"]
    V -->|Duyệt đúng phiên bản| S
    Q["Câu hỏi và danh tính"] --> A["Lọc bản mới nhất, tenant, quyền và trạng thái"]
    S --> A
    A --> K["Xếp hạng từ khóa"]
    K -->|Tùy chọn| L["Sắp lại bằng LSA"]
    L --> U["Audit và trích nguồn"]
    K -->|Mặc định| U
```

| Thành phần | Vị trí nên mở | Trách nhiệm |
|---|---|---|
| Điểm vào | [processor.py](../processor.py), [ingestion/cli.py](../ingestion/cli.py) | Phân tích lệnh, mở kho, trả kết quả |
| Trích xuất | [readers.py](../ingestion/readers.py), [ocr.py](../ingestion/ocr.py) | Chuyển nhiều định dạng thành vị trí, tiêu đề, nội dung và điểm OCR |
| Chuẩn hóa | [normalize.py](../ingestion/normalize.py) | Nhận diện thông tin cá nhân, đổi cách viết ngày và tiền, cắt đoạn dài |
| Kho tài liệu | [store.py](../ingestion/store.py) | Kiểm tra trùng, quản lý phiên bản, duyệt OCR, lọc quyền, gọi tìm kiếm |
| Research | [research.py](../research.py), [vectors.py](../ingestion/vectors.py) | Tính độ phủ từ khóa và thử sắp xếp lại bằng vector |
| Audit | [audit.py](../audit.py) | Đọc lại phạm vi cho phép, đối chiếu các cụm số và trả đoạn có nguồn |
| Báo cáo | [demo_business/run_report.py](../demo_business/run_report.py) | Chạy báo cáo từ dữ liệu CRM có cấu trúc của V1 |

**Phạm vi tích hợp.** `processor.py search` dùng lại hàm `rank` và `audit` của V1, truyền trọng số rỗng. `app.py` vẫn đọc Markdown/TXT bằng `read_docs()`. V2 không tự đưa tài liệu vào kho V1, bảng kế toán, dữ liệu LoRA hoặc dịch vụ web. Nếu cần tổng nợ của 200 hóa đơn, hãy nhập dữ liệu đã đối soát vào bảng nghiệp vụ và dùng SQL tính tổng theo kỳ, đơn vị tiền và trạng thái. Một đoạn trích phù hợp chỉ chứng minh nội dung của đoạn đó.

## 3. Vì sao phải token hóa?

Máy cần một quy tắc chuyển văn bản thành các đơn vị có thể so sánh hoặc tra cứu. Ví dụ, tìm nguyên chuỗi “Cho tôi biết công nợ quá hạn” trong CSV ở trên sẽ bỏ sót ô “Công nợ quá hạn”. Tách từ khóa rồi chuẩn hóa chữ hoa giúp hai bên có phần chung. Với LLM, mục đích khác đi. Mô hình cần một chuỗi chỉ số để lấy vector tương ứng trong bảng embedding đã học và giữ trật tự các đơn vị trong câu.

### 3.1. Chạy chính hàm tìm kiếm trong dự án

```bash
python - <<'PY'
from processor import tokens
from research import features
q = "Cho tôi biết công nợ quá hạn"
print(sorted(tokens(q)))
print(dict(sorted(features(q).items())))
print(tokens("đã thanh toán") == tokens("không thanh toán"))
PY
```

Kết quả là `['công', 'hạn', 'nợ', 'quá']`, mỗi từ có trọng số `0.5`. Dòng cuối trả `True`. Hãy dừng lại ở đây để xem vì sao.

1. `tokens()` đổi về chữ thường và chuẩn Unicode NFC để các cách mã hóa dấu tương đương cho cùng kết quả.
2. Biểu thức `\w+` tách các cụm ký tự chữ, số và dấu gạch dưới. “Công nợ” thành hai đơn vị. Đây là cách tách đơn giản, chưa ghép từ đa âm tiết tiếng Việt.
3. Hàm chuyển thành tập hợp, bỏ từ lặp và loại danh sách `STOP`. Cả “đã” và “không” có trong danh sách cũ. Vì vậy, hai trạng thái trái nghĩa có thể trùng từ khóa. **Không suy ra trạng thái thanh toán từ điểm tìm kiếm.** Dùng cột trạng thái đã xác minh và kiểm tra riêng các câu phủ định khi mở rộng.
4. `features()` đặt mỗi chiều hiện diện bằng `1 / √4 = 0,5`. Theo thứ tự từ vựng `[công, hạn, nợ, quá, thuế]`, câu hỏi tương ứng `[0.5, 0.5, 0.5, 0.5, 0]`. Python chỉ lưu bốn phần tử khác 0. Đây là **vector thưa**.

### 3.2. Xem token ID thật của Qwen

Nếu có sẵn tệp `tokenizer.json` của model MLX, truyền đường dẫn vào demo. Lệnh dưới tìm đúng dòng model dùng trong [lora/run_pipeline.sh](../lora/run_pipeline.sh) trên máy thực hành.

```bash
MODEL_HOME="$HOME/.cache/huggingface/hub/models--mlx-community--Qwen3-4B-Instruct-2507-4bit"
TOK=$(find "$MODEL_HOME/snapshots" -name tokenizer.json -print -quit)
python processor.py demo --tokenizer "$TOK"
```

Trong lần chạy với Qwen3-4B-Instruct-2507-4bit, trường `llm` có 7 ID. Demo tắt token đặc biệt để chỉ quan sát câu hỏi.

| Đoạn văn bản theo vị trí | Cho | tôi | biết | công | nợ | quá | hạn |
|---|---:|---:|---:|---:|---:|---:|---:|
| ID | 25615 | 128296 | 128345 | 62029 | 138178 | 128459 | 129572 |

Trường `offsets` cho biết khoảng ký tự gốc của mỗi token, kể cả khoảng trắng đầu đơn vị. `decoded` khôi phục câu ban đầu. ID lớn hơn không hàm ý nghĩa gần hơn hay quan trọng hơn. Bộ từ vựng khác có thể chia một từ thành nhiều mảnh và trả ID khác. Khi gọi LLM, cần đếm thêm chỉ dẫn hệ thống, mẫu hội thoại, câu hỏi, các đoạn trích và phần dành cho đầu ra. Xem cách tạo prompt trong [lora/evaluate.py](../lora/evaluate.py), hàm `generate_all`.

## 4. Embedding vector biểu diễn điều gì?

Một embedding đặt một đơn vị dữ liệu vào một không gian số. Để so sánh hai đoạn, cả hai phải được mã hóa bằng cùng bộ biến đổi. Trong LLM, mỗi token ID tra một hàng của ma trận embedding, sau đó các tầng mô hình xử lý ngữ cảnh. Trong truy xuất, ta thường cần **một vector cho cả câu hoặc đoạn**. Chỉ lấy các ID của câu để tính khoảng cách sẽ không tạo ra độ gần ngữ nghĩa có ích.

### 4.1. Tự tính độ gần cosine

Giả sử câu hỏi có vector `q = [1, 0]`, đoạn A có `[0.8, 0.6]` và B có `[0, 1]`. Ba vector đều có độ dài 1. Cosine là tích vô hướng chia cho tích độ dài, do đó A đạt 0,8 và B đạt 0. Quy ước trong code là trả điểm 0 cho vector rỗng hoặc có độ dài gần 0. Ví dụ tay này minh họa hình học. Các số thực của bài demo được tính từ văn bản dưới đây.

### 4.2. Học một không gian hai chiều ngay trên máy

Chạy `python processor.py demo` rồi mở hàm `similarities()` trong [vectors.py](../ingestion/vectors.py). Đây là **LSA** (phân tích ngữ nghĩa tiềm ẩn), một cách tạo embedding bằng thống kê trên tập văn bản nhỏ.

1. Tạo ma trận có một hàng cho mỗi đoạn và một cột cho mỗi từ khóa. Ghi 1 nếu từ xuất hiện, 0 nếu vắng mặt.
2. Nhân mỗi cột với `log((1 + N) / (1 + df)) + 1`. Trong đó N là số đoạn, df là số đoạn chứa từ. Từ ít gặp có trọng số cao hơn.
3. Dùng `numpy.linalg.svd` để tìm hai hướng chính của ma trận. Chiếu cả câu hỏi và các đoạn lên **cùng hai hướng**. Hai tọa độ nhận được là embedding của ví dụ.
4. Chuẩn hóa độ dài rồi tính cosine. Hàm trả cả tọa độ trước chuẩn hóa và điểm sau chuẩn hóa.

| Văn bản | Vector trong lần chạy mẫu | Cosine với câu hỏi |
|---|---|---:|
| Cho tôi biết công nợ quá hạn | [−2.5751, 0] | 1,0 |
| Hóa đơn công nợ quá hạn | [−3.9162, 0] | 1,0 |
| Hóa đơn chưa thanh toán | [−2.6460, 0] | 1,0 |
| Doanh số theo khu vực | [0, −2.4188] | 0,0 |
| Báo cáo doanh số tháng | [0, −3.5799] | 0,0 |

Dấu của một trục SVD có thể đảo đồng thời cho mọi vector mà cosine vẫn giữ nguyên. Điểm đáng chú ý là **“chưa thanh toán” cũng đạt 1,0 dù hóa đơn có thể chưa đến hạn**. Hai chiều đã làm mất khác biệt đó. Cosine 1,0 chỉ nói hai vector cùng hướng. Nó không phải xác suất thông tin đúng.

### 4.3. Dùng trong tìm kiếm

```bash
python processor.py search "Công nợ quá hạn" --tenant sen --role finance --lsa
```

Với dữ liệu ví dụ, chỉ một đoạn qua ngưỡng nên lệnh trên không cần tính lại thứ tự. Khi có từ hai ứng viên, `--lsa` xây không gian từ các đoạn được phép xem và sắp xếp lại các ứng viên. `research.rank` trước đó yêu cầu độ phủ có trọng số tối thiểu 75% và, với trọng số học rỗng, ít nhất hai từ khóa trùng. Câu hỏi chỉ một từ có thể bị từ chối. Đoạn đã trượt ngưỡng sẽ không được LSA đưa lại vào danh sách.

`audit()` vẫn xem toàn bộ ứng viên đã qua ngưỡng, kể cả khi chỉ trả đoạn đầu. Hai hóa đơn khác số có thể dẫn đến yêu cầu đối chiếu thủ công. Audit so các cụm chữ số, chưa phân biệt mã hóa đơn, ngày hay số tiền. Cần đọc nguồn khi nội dung có phủ định, trạng thái hoặc điều kiện ngoại lệ.

## 5. Processor đọc tài liệu nghiệp vụ như thế nào?

Hàm `read()` phát ra từng khối dạng `(loc, section, body, score)`. Ví dụ một dòng bảng có `loc="CSV R2"`, còn dòng thứ ba OCR ở trang 2 có `loc="p2/OCR3"`. Điểm `None` cho biết đọc trực tiếp. `chunks()` che dữ liệu cá nhân và chuẩn hóa cả tiêu đề lẫn nội dung trước khi lưu.

| Đầu vào | Cách xử lý | Điều cần kiểm tra |
|---|---|---|
| TXT, Markdown | UTF-8, nhóm theo dòng trống, tiêu đề `#`, “Điều”, “Mục”, “Chương”, “Phần” và tên chứng từ | Giữ tiêu đề hiện hành gần nhất. Tài liệu có nhiều cấp chưa giữ đầy đủ đường dẫn cha |
| PDF | PDFium đọc lớp chữ từng trang. Trang thiếu chữ được dựng thành ảnh và OCR | Trang chỉ có số trang dạng chữ và phần thân là ảnh cần `--force-ocr`. PDF nhiều cột, bảng phức tạp có thể sai thứ tự |
| DOCX | Đọc đoạn văn và bảng theo thứ tự xuất hiện, nhận diện kiểu Heading/Title | Chưa OCR ảnh nhúng, chú thích, đầu và chân trang |
| DOC | Bật `--legacy-office` cho tệp tin cậy. macOS dùng `textutil`, máy khác cần `soffice` của LibreOffice | Kiểm tra bố cục sau khi chuyển sang DOCX |
| XLSX | `openpyxl` đọc từng sheet hiển thị. Dòng đầu có dữ liệu là tên cột. Từ chối ô công thức hoặc lỗi | Xuất bản chỉ có giá trị. Hàng/cột ẩn trong sheet hiển thị vẫn có thể được đọc |
| XLS | `xlrd` với `--legacy-office`, lấy giá trị lưu sẵn | Kết quả công thức lưu sẵn có thể cũ. Cần đối chiếu bản đã tính lại |
| CSV | UTF-8, hỗ trợ BOM, dò dấu phẩy, chấm phẩy hoặc tab. Ghép tên cột với giá trị từng dòng | Tên cột phải đầy đủ và duy nhất. Đặt giá trị chứa dấu phân cách trong dấu nháy kép |
| PNG, JPEG, TIFF | Tách dòng ngang, chạy bộ nhận dạng ONNX trên CPU | Ưu tiên ảnh thẳng, sáng, tương phản cao. OCR không tự tách bảng nhiều cột |

### 5.1. Quan sát dữ liệu trước khi lập chỉ mục

```bash
python - <<'PY'
from pathlib import Path
from ingestion.readers import read
from ingestion.normalize import chunks
p = Path("examples/processor/cong-no.csv")
blocks = read(p.read_bytes(), p.suffix)
print(chunks(blocks)[0])
PY
```

Một dòng tương ứng một hóa đơn giúp giữ mã, ngày và tiền cùng nhau. Quy tắc cắt cố định mỗi 900 ký tự ngay từ đầu có thể ghép nửa cuối hóa đơn HD-101 với đầu HD-102. V2 tách theo đơn vị nghiệp vụ trước, chỉ chia tiếp khi thân đoạn vượt 900 ký tự. Khi đó các phần dùng cùng `loc` và có `part` riêng. Giới hạn theo ký tự chưa bảo đảm vừa cửa sổ token của model.

| Dữ liệu gốc | Sau khi xử lý | Quy ước |
|---|---|---|
| `22/12/2026` | `2026-12-22` | Ngày trước tháng. Ngày không tồn tại như 31/02/2026 gây lỗi |
| `1.250.000 đ` | `1250000 VND` | VND nguyên, chấp nhận đ, ₫, VNĐ hoặc VND |
| `1,234.56 USD` | `1234.56 USD` | Dùng Decimal, giữ hai chữ số thập phân |
| `1.234,56 EUR` | `1234.56 EUR` | Không tự đổi tỷ giá |
| `demo@example.org` | `[EMAIL]` | Gắn loại phát hiện trong `pii` |
| `Họ tên: Nguyễn Văn A` | `Họ tên: [PRIVATE]` | Che theo tên trường quen thuộc |

Nếu số tiền không có đơn vị, bộ đọc bảng thử lấy VND, VNĐ, USD hoặc EUR từ tên cột. Chuỗi số thuần không có dấu hiệu tiền tệ được giữ nguyên. Chỉ dùng dữ liệu có quy ước phân cách rõ ràng. Với USD/EUR, một dấu phân cách theo sau bởi ba chữ số được hiểu là phân nhóm nghìn. Không dùng quy tắc này cho giá đơn vị cần ba số lẻ.

Bộ nhận diện PII dùng biểu thức chính quy cho email, một số số di động Việt Nam, chuỗi 12 số bắt đầu bằng 0 và trường có nhãn như STK, CCCD, địa chỉ, họ tên. Tên tự do, số viết cách lạ hoặc chữ OCR sai có thể lọt. Cũng có thể che nhầm mã đơn. Không đặt PII trong `tenant`, `doc-id`, tên vai trò hoặc câu lệnh shell. Tệp gốc vẫn còn ở nơi bạn lưu. SQLite lưu nội dung đã qua quy tắc che, bao gồm bản chờ duyệt, và không tự mã hóa.

### 5.2. OCR hóa đơn và kiểm duyệt

Trong [ocr.py](../ingestion/ocr.py), ảnh được xoay theo EXIF, lọc điểm tối rồi nhóm thành dải dòng. Mỗi dải được đổi về chiều cao 48 pixel, đưa qua `PP-OCRv6_rec_small.onnx`. Bộ giải mã CTC gộp ký tự dự đoán lặp liên tiếp và bỏ nhãn trống. Điểm hiển thị là trung bình điểm ký tự được giữ. Bộ tách dòng hiện tại không xử lý tốt ảnh nghiêng, dấu mộc hoặc đường kẻ dày.

Trong lần thử ảnh tiếng Việt, chương trình đọc đúng `22/12/2026` và `1.250.000 VND`, nhưng “Tổng tiền” thành “Tồng tin” dù điểm dòng xấp xỉ 0,98. Vì thế chỉ cần một trang dùng OCR là **toàn bộ phiên bản chuyển sang pending**.

Tạo ảnh hóa đơn giả để thử quy trình ngay trong thư mục dự án. Lệnh đầu dùng đúng ảnh mẫu sinh bởi bộ kiểm thử.

```bash
python -c 'from tests_processor.test_processor import receipt; receipt().save("receipt-demo.png")'
python processor.py ingest receipt-demo.png --tenant sen --doc-id scan01 --roles finance
python processor.py preview --tenant sen --doc-id scan01 --version 1
```

Mở ảnh và so từng dòng với trường `text`. Kiểm tra mã hóa đơn, bên bán, ngày, tiền trước thuế, thuế, tổng và dữ liệu cá nhân nếu có. Nếu sai, giữ trạng thái chờ duyệt, sửa nguồn hoặc quét lại rồi nhập cùng mã. Chỉ chạy lệnh sau khi bản xem trước khớp ảnh.

```bash
python processor.py approve --tenant sen --doc-id scan01 --version 1
python processor.py search "1250000 VND" --tenant sen --role finance
```

Nếu kho đã có HD-101 với cùng số tiền, Audit có thể yêu cầu đối chiếu hai nguồn. Muốn thử riêng ảnh, sử dụng cùng `--db scan-lab.sqlite3` từ lúc nhập đến khi tìm kiếm. `approve` ghi thời điểm duyệt UTC. Bản cũ đã bị thay thế không thể duyệt. Việc duyệt chỉ cho phép truy xuất, chưa ghi bút toán.

## 6. Trùng lặp, phiên bản và quyền đọc

Thử đổi quyền trên đúng tệp CSV ở mục 1, không cần sửa nội dung.

```bash
python processor.py ingest examples/processor/cong-no.csv --tenant sen --doc-id hoadon --roles finance
python processor.py ingest examples/processor/cong-no.csv --tenant sen --doc-id hoadon --roles accounting
python processor.py history --tenant sen --doc-id hoadon
python processor.py search "Công nợ quá hạn" --tenant sen --role finance
python processor.py search "Công nợ quá hạn" --tenant sen --role accounting
```

| Trường hợp | Kết quả khi bắt đầu với bản 1 của mục 1 |
|---|---|
| Nhập lại cùng tệp, cùng ID, quy tắc đọc, nội dung trích xuất và quyền | `unchanged`, lịch sử vẫn có một dòng |
| Cùng bytes với một bản hiện hành khác ID trong cùng tenant | Từ chối tạo bản trùng. Không tự cộng thêm quyền |
| Đổi quyền sang `accounting` | Tạo bản 2. `finance` không được đọc bản 1 qua tìm kiếm |
| Đổi nội dung và giữ ID | Tạo bản tiếp theo. Nếu bản mới chờ OCR, bản cũ cũng không hiện trong tìm kiếm |
| Đổi tenant | Không dùng chung lịch sử hoặc danh sách ứng viên |

Khóa chính là `(tenant, doc_id, version)`. SHA-256 tính trên bytes gốc, vì thế hai PDF cùng nội dung nhưng khác metadata có thể có hai dấu vân tay. Cơ chế hiện tại không gộp tài liệu gần giống. Giao dịch `BEGIN IMMEDIATE` tuần tự hóa bước kiểm tra và ghi phiên bản. Lỗi đọc xảy ra trước khi ghi sẽ giữ nguyên phiên bản cũ.

**Lưu ý khi triển khai nhiều người.** Đây là CLI quản trị cục bộ. Bất kỳ ai có quyền chạy lệnh đều có thể tự truyền `--role` hoặc mở SQLite. Các lệnh nhập, lịch sử, xem trước và duyệt dành cho người quản trị tin cậy. Khi triển khai API, hãy lấy tenant và nhóm từ phiên đăng nhập đã xác thực tại máy chủ, kiểm tra quyền quản trị riêng, khóa quyền truy cập trực tiếp tệp DB và áp dụng cùng bộ lọc trước mọi truy xuất, cache, embedding, prompt và xuất dữ liệu.

## 7. Kiểm thử và lộ trình đưa vào vận hành

```bash
python -m unittest discover -s tests_processor -v
python accept_v1.py
```

Bộ [test_processor.py](../tests_processor/test_processor.py) kiểm tra chuẩn hóa, che PII trước khi ghi, cắt theo tiêu đề, truy xuất CSV, DOC/DOCX, XLS/XLSX, PDF hỗn hợp, OCR ảnh, chống duyệt nhầm bản, trùng lặp, thu hồi quyền, xung đột số và demo vector. Kiểm thử DOC cần `textutil` hoặc `soffice`. Tệp đọc tối đa 25 MiB, PDF/ảnh nhiều trang tối đa 150 trang, mỗi ảnh tối đa 20 megapixel. Kho thử nghiệm vẫn đọc các đoạn được phép vào RAM cho mỗi truy vấn. LSA từ chối trên 1.000 đoạn hoặc trên 2 triệu phần tử ma trận.

| Ưu tiên đề xuất | Việc cần bổ sung | Tiêu chí nghiệm thu đề xuất |
|---|---|---|
| P0 · Trước khi dùng dữ liệu thật | Xác thực, phân quyền quản trị và người duyệt, tách tenant, mã hóa lưu trữ, nhật ký truy cập, quy định xóa cả bản cũ | Tài khoản sai tenant, mất quyền hoặc tự khai vai trò không đọc được nội dung qua bất kỳ API, cache hay log nào |
| P0 · Trước khi nhận chứng từ ngoài | Cô lập tiến trình đọc tệp, chặn mạng, hạn mức CPU/RAM/thời gian, quét tệp, kiểm tra PII theo bộ mẫu của doanh nghiệp | Tệp hỏng, tài liệu quá lớn và PII bỏ sót trong bộ kiểm thử bắt buộc đều bị chặn hoặc cách ly |
| P0 · Trước khi ghi sổ | Trích trường theo mẫu hóa đơn, lưu liên kết tới nguồn bất biến, kiểm tra tổng và duyệt hai người với bản có chênh lệch | Không có giao dịch từ bản chưa duyệt hoặc sai tổng. Đo độ chính xác riêng cho mã, ngày, tiền và thuế trên mẫu đã gán nhãn |
| P1 · Khi tăng số lượng tài liệu | Dùng hàng đợi, lưu chỉ mục theo phiên bản và mô hình embedding tiếng Việt cục bộ, kết hợp từ khóa và vector | So sánh Recall@5, tỷ lệ trả sai khi thiếu căn cứ và độ trễ p95 với V1. Thay quyền phải vô hiệu hóa kết quả lưu đệm |
| P2 · Khi muốn đổi cách trả lời | Chỉ đưa mẫu đã duyệt, đã ẩn danh vào [quy trình LoRA](../lora/README.md) | Tách tập đánh giá theo tài liệu, so sánh model gốc và adapter về trích dẫn, từ chối và giữ đúng số liệu |

**Cách chọn nơi sửa.** Nếu một số tiền sai ngay trong `preview`, kiểm tra OCR và chuẩn hóa. Nếu đoạn đúng đã có trong kho nhưng không được chọn, kiểm tra phiên bản, quyền, từ khóa và xếp hạng. Nếu trích dẫn đúng nhưng cần đổi văn phong, lúc đó mới cân nhắc prompt hoặc LoRA. Khi dữ liệu CRM thay đổi, cập nhật nguồn và chỉ mục. Không cần huấn luyện lại để thay số dư.
