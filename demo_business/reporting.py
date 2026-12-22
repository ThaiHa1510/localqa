from metrics_v1 import monthly_report
from db_v1 import ROOT

LABELS = {
    'issued_net':'Hóa đơn phát hành trước VAT','output_vat':'VAT mô phỏng khi phát hành',
    'issued_gross':'Tổng gồm VAT','credit_net':'Điều chỉnh giảm trước VAT',
    'credit_vat':'VAT điều chỉnh giảm','adjusted_net':'Giá trị sau điều chỉnh trước VAT',
    'adjusted_vat':'VAT sau điều chỉnh','adjusted_gross':'Giá trị sau điều chỉnh gồm VAT',
    'cash_collected':'Tiền thu','refunds':'Tiền hoàn','cash_net':'Thực thu ròng',
    'opening_ar_net':'Phải thu ròng đầu kỳ','ar':'Phải thu cuối kỳ',
    'customer_credit':'Số dư có của khách','overdue':'Nợ quá hạn'
}


def percent(v):
    return 'N/A' if v is None else v+'%'


def render_markdown(report):
    c,f=report['crm'],report['finance']
    lines=[f"# An Phú · Báo cáo {report['period']}",'',
           f"Kỳ đến hết {report['through']} · Chốt cohort {report['cohort_as_of']} · {report['definitions_version']}",'',
           '## Kinh doanh','',
           f"Trong {c['new_leads']} lead mới có {c['won_from_cohort']} lead thắng. Tỷ lệ thắng đạt {percent(c['cohort_win_rate_percent'])}.",
           f"Tổng deal thắng trong kỳ theo ngày ký là {c['won_leads']}.",
           f"Có {c['unknown_status']} lead thiếu ngày mất, chưa xác định được trạng thái lịch sử.",'']
    for key,title in [('source','Kênh'),('owner','Phụ trách')]:
        lines.extend([f'| {title} | Lead | Thắng | Tỷ lệ |','|---|---:|---:|---:|'])
        for r in c['by_'+key]:
            name=r[key].replace('|','/').replace('<','&lt;').replace('\\n',' ')
            lines.append(f"| {name} | {r['leads']} | {r['won']} | {percent(r['cohort_win_rate_percent'])} |")
        lines.append('')
    lines.extend(['## Hóa đơn và dòng tiền','','| Chỉ số | VND |','|---|---:|'])
    for k,label in LABELS.items():
        lines.append(f"| {label} | {f[k+'_vnd']:,} |".replace(',','.'))
    lines.extend(['','## Tuổi nợ','','| Nhóm | VND |','|---|---:|'])
    for k,label in zip(('current','days_1_30','days_31_60','days_61_90','days_91_plus'),
                       ('Chưa quá hạn','1–30 ngày','31–60 ngày','61–90 ngày','Trên 90 ngày')):
        lines.append(f"| {label} | {f['aging_vnd'][k]:,} |".replace(',','.'))
    lines.extend(['',f"Đã đối soát {sum(report['audit'].values())}/{len(report['audit'])} nhóm. Nguồn SQL gồm cohort.sql và balances.sql.",
                  '', 'Dữ liệu mô phỏng phục vụ đối soát nội bộ. Không dùng để kê khai thuế.',''])
    return '\n'.join(lines)
