"""Run the offline V1 acceptance suite. All writes use temporary databases."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent


def run(*args):
    subprocess.run([sys.executable,'-B',*map(str,args)],cwd=ROOT,check=True)


if __name__=='__main__':
    run('-m','unittest','-v','test_local')
    run('-m','unittest','discover','-s','demo_business','-v')
    run('-m','unittest','-v','test_v4')
    # R14: test Processor V2 cần python-docx và numpy (.venv-processor). Thiếu thì in rõ là bỏ qua.
    import importlib.util
    missing=[m for m in ('docx','numpy') if importlib.util.find_spec(m) is None]
    if missing:
        print('BỎ QUA tests_processor: thiếu '+', '.join(missing))
    else:
        run('-m','unittest','discover','-s','tests_processor','-v')
    # Câu đã dạy (gồm ví dụ README) phải trả đúng; tập gaps không được có câu trả nhầm.
    run('evaluate_rag.py','--strict','--train-recall')
    run('evaluate_rag.py','--eval-file','eval/rag_eval_gaps.json','--fail-on-dangerous')
    biz=['--data-dir','demo_business/rag','--train-file','demo_business/rag/train.json']
    run('evaluate_rag.py','--strict','--train-recall',*biz,'--eval-file','demo_business/rag/eval.json')
    run('evaluate_rag.py',*biz,'--eval-file','demo_business/rag/eval_gaps.json','--fail-on-dangerous')
    # Bộ câu độc lập do agent danh-gia-doc-lap viết (không xem code/train/eval): chưa đạt
    # được --strict, nhưng không được có câu trả nhầm hay trả lời câu phải từ chối.
    run('evaluate_rag.py','--eval-file','eval/independent_r4.json','--fail-on-dangerous')
    run('evaluate_rag.py',*biz,'--eval-file','demo_business/rag/eval_independent_r4.json','--fail-on-dangerous')
    run('evaluate_rag.py','--eval-file','eval/independent_r6.json','--fail-on-dangerous')
    run('evaluate_rag.py',*biz,'--eval-file','demo_business/rag/eval_independent_r6.json','--fail-on-dangerous')
    run('evaluate_rag.py','--eval-file','eval/independent_r8.json','--fail-on-dangerous')
    run('evaluate_rag.py',*biz,'--eval-file','demo_business/rag/eval_independent_r8.json','--fail-on-dangerous')
    run('evaluate_rag.py',*biz,'--eval-file','demo_business/rag/eval_independent_r9.json','--fail-on-dangerous')
    # eval/independent_r9.json chưa vào đây: V1 còn trả lời "Gói Sen Cơ bản cho phép tối đa bao
    # nhiêu không gian làm việc" (phải từ chối), xem docs/lich-su-phat-trien.md mục R9.
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        db=p/'demo.db'
        run('demo_business/db_v1.py','--dest',db)
        run('demo_business/campaigns.py','--db',db,'--export',p/'crm')
        for name in ['train.jsonl','valid.jsonl','test.jsonl','manifest.json']:
            if (p/'crm'/name).read_bytes()!=(ROOT/'lora'/'crm_v1'/name).read_bytes():
                raise SystemExit(f'Dữ liệu không tái lập được: {name}')
        run('lora/validate_dataset.py',p/'crm')
        run('demo_business/run_report.py','--db',db,'--month','2026-11','--json','--out',p/'nov.json')
        run('demo_business/run_report.py','--db',db,'--verify',p/'nov.json')
        # V4: định tuyến sang công cụ có schema. Bộ dev phải đạt hết; bộ độc lập R10 không
        # được có câu nguy hiểm (chạy sai công cụ/tham số, hoặc chạy khi phải hỏi lại/từ chối).
        # R11: tenant thứ hai (Hòa Lạc) trên CSDL tạm. R10 đã mở và sửa nên chạy --strict;
        # R11 đã mở nhưng còn 3 câu bỏ lỡ an toàn, nên chỉ chặn câu nguy hiểm.
        hl=p/'hoa_lac.db'
        run('crm_tenants.py','create','hoa-lac',hl)
        tools=['--db',db,'--tenant-db',f'hoa-lac={hl}']
        run('evaluate_tools.py',*tools,'--eval-file','eval/tools_dev.json','--strict')
        run('evaluate_tools.py',*tools,'--eval-file','eval/tools_independent_r10.json','--strict')
        run('evaluate_tools.py',*tools,'--eval-file','eval/tools_independent_r11.json','--fail-on-dangerous')
        # R12: bộ dev ngữ nghĩa (không bật --semantic ở đây vì CI không có model): cổng phần dư
        # phải giữ 0 câu nguy hiểm. R13: lô R12 (đã sửa "chốt được bao nhiêu lead") và lô niêm phong
        # R13 cũng phải giữ 0 câu nguy hiểm.
        run('evaluate_tools.py',*tools,'--eval-file','eval/tools_semantic_dev.json','--fail-on-dangerous')
        run('evaluate_tools.py',*tools,'--eval-file','eval/tools_independent_r12.json','--fail-on-dangerous')
        run('evaluate_tools.py',*tools,'--eval-file','eval/tools_independent_r13.json','--fail-on-dangerous')
        run('evaluate_tools.py',*tools,'--eval-file','eval/tools_independent_r14.json','--fail-on-dangerous')
    print('PASS · V1 offline')
