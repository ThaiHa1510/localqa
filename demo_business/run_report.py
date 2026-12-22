import argparse
import json
from pathlib import Path
from db_v1 import DEFAULT
from metrics_v1 import monthly_report, close_period, verify_report
from reporting import render_markdown


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--month',help='YYYY-MM')
    parser.add_argument('--db',type=Path,default=DEFAULT)
    parser.add_argument('--as-of',help='YYYY-MM-DD, tính hết ngày')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--json',action='store_true')
    parser.add_argument('--verify',type=Path,help='Đối chiếu báo cáo JSON với SQLite')
    parser.add_argument('--close',action='store_true',help='Khóa dữ liệu đến hết tháng, chỉ dùng trên DB thử nghiệm')
    a=parser.parse_args()
    if a.verify:
        if a.close or a.month or a.as_of:
            parser.error('--verify chỉ nhận báo cáo JSON và --db')
        verify_report(a.db,json.loads(a.verify.read_text(encoding='utf-8')))
        print('Báo cáo JSON khớp dữ liệu và quy tắc V1.')
        return
    if not a.month or (a.close and (a.as_of or a.out)):
        parser.error('Cần --month. --close không đi cùng --as-of hoặc --out.')
    report=close_period(a.db,a.month) if a.close else monthly_report(a.db,a.month,a.as_of)
    text=json.dumps(report,ensure_ascii=False,indent=2) if a.json else render_markdown(report)
    if a.out:
        with a.out.open('x',encoding='utf-8') as output:
            output.write(text)
    else:
        print(text)


if __name__=='__main__':
    main()
