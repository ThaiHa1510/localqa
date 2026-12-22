# R6: E5 làm bước dự phòng khi V1 từ chối (thí nghiệm)

Từ R7, quy tắc này nằm trong [semantic.py](../../semantic.py) (`app.py`/`evaluate_rag.py --semantic`) và cho đúng các số dưới đây. Các script giữ lại để đối chiếu.

Quy tắc đã chốt trước khi chạy lô niêm phong:

1. Chạy V1 như cũ (`rank` → `select` → `audit`). Nếu `rank` có kết quả thì dùng V1.
2. Nếu `rank` rỗng: E5 lấy 3 đoạn cosine cao nhất trong các đoạn qua cổng số và phủ định của V1.
3. Qwen3-4B + adapter `localqa-v2` đọc 3 đoạn theo prompt `lora/prompt.py`. Chỉ nhận khi model trích **đoạn [1]**, tức đoạn đứng đầu của E5.
4. Model gốc (không adapter) trả lời CÓ/KHÔNG: "đoạn này có trả lời trực tiếp câu hỏi không".
5. Đoạn được nhận đi qua `audit` cùng `research.related`. Hệ thống trích nguyên văn dòng nguồn, không dùng chữ model sinh ra.

Cần hai môi trường: `.venv-rag` cho E5 (bước 1) và `.venv` cho mlx (bước 2, 3).

```bash
E=experiments/r6_e5_du_phong; T=$TMPDIR
.venv-rag/bin/python $E/candidates.py $T/c.json data train.json eval/independent_r6.json
.venv/bin/python $E/reader.py $T/c.json $T/r.json
.venv/bin/python $E/verify.py $T/r.json $T/v.json base
python3 $E/final.py data train.json $T/v.json -v
```

Kết quả và kết luận: [docs/lich-su-phat-trien.md](../../docs/lich-su-phat-trien.md), mục R6.
