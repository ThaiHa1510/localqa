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
    run('evaluate_rag.py','--strict')
    run('evaluate_rag.py','--strict','--data-dir','demo_business/rag',
        '--train-file','demo_business/rag/train.json','--eval-file','demo_business/rag/eval.json')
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
    print('PASS · V1 offline')
