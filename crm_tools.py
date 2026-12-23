"""V4: công cụ số liệu CRM có schema, chạy trên CSDL chỉ đọc theo phiên (docs/v4-cong-cu.md).

Không có đường chạy SQL tùy ý: mọi giá trị đến từ metrics_v1.monthly_report, vốn chỉ chạy
các tệp SQL định sẵn trong demo_business/sql/. Tham số được kiểm theo schema trước khi chạm
CSDL. Tenant và CSDL lấy từ Session do bên gọi đã xác thực tạo ra, không từ câu hỏi hay model.
"""
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'demo_business'))

# Ánh xạ tenant -> CSDL nằm ở phía máy chủ. Câu hỏi không bao giờ chạm vào bảng này.
# Tạo CSDL còn thiếu: python3 crm_tenants.py setup
TENANTS = {'an-phu': ROOT / 'demo_business' / 'company_v1.sqlite3',
           'hoa-lac': ROOT / 'tenants' / 'hoa_lac.sqlite3'}
# Tên hiển thị: router dùng để nhận ra câu hỏi về doanh nghiệp khác tenant của phiên.
TENANT_NAMES = {'an-phu': 'An Phú', 'hoa-lac': 'Hòa Lạc'}
ROLES = {'sales': {'crm'}, 'finance': {'crm', 'finance'}, 'manager': {'crm', 'finance'}}

# metric -> (nhóm, đường dẫn trong báo cáo, đơn vị, nhãn)
METRICS = {
    'new_leads': ('crm', ('crm', 'new_leads'), 'lead', 'Lead mới'),
    'qualified_leads': ('crm', ('crm', 'qualified_leads'), 'lead', 'Lead qualified trong cohort'),
    'won_from_cohort': ('crm', ('crm', 'won_from_cohort'), 'lead', 'Lead thắng trong cohort'),
    'lost_from_cohort': ('crm', ('crm', 'lost_from_cohort'), 'lead', 'Lead mất trong cohort'),
    'cohort_win_rate_percent': ('crm', ('crm', 'cohort_win_rate_percent'), '%', 'Tỷ lệ thắng cohort'),
    'won_leads': ('crm', ('crm', 'won_leads'), 'deal', 'Deal thắng theo ngày ký'),
    'issued_net_vnd': ('finance', ('finance', 'issued_net_vnd'), 'VND', 'Doanh thu hóa đơn chưa VAT'),
    'output_vat_vnd': ('finance', ('finance', 'output_vat_vnd'), 'VND', 'VAT đầu ra'),
    'issued_gross_vnd': ('finance', ('finance', 'issued_gross_vnd'), 'VND', 'Tổng hóa đơn gồm VAT'),
    'cash_collected_vnd': ('finance', ('finance', 'cash_collected_vnd'), 'VND', 'Tiền đã thu'),
    'refunds_vnd': ('finance', ('finance', 'refunds_vnd'), 'VND', 'Tiền hoàn'),
    'cash_net_vnd': ('finance', ('finance', 'cash_net_vnd'), 'VND', 'Thực thu ròng'),
    'ar_vnd': ('finance', ('finance', 'ar_vnd'), 'VND', 'Phải thu cuối kỳ'),
    'overdue_vnd': ('finance', ('finance', 'overdue_vnd'), 'VND', 'Nợ quá hạn'),
    'customer_credit_vnd': ('finance', ('finance', 'customer_credit_vnd'), 'VND', 'Số dư có của khách'),
    'invoice_count': ('finance', ('finance', 'invoice_count'), 'hóa đơn', 'Số hóa đơn phát hành'),
}

MONTH = r'[0-9]{4}-(0[1-9]|1[0-2])'
DAY = r'[0-9]{4}-[0-9]{2}-[0-9]{2}'
SCHEMAS = {
    'kpi': dict(required={'metric', 'month'}, optional={'as_of'}),
    'breakdown': dict(required={'by', 'month'}, optional={'as_of'}),
    'aging': dict(required={'month'}, optional={'as_of'}),
    'compare': dict(required={'metric', 'month', 'other_month'}, optional=set()),
}
GROUP = {'breakdown': 'crm', 'aging': 'finance'}


class ToolError(ValueError):
    """Lời gọi sai schema hoặc không được phép. Không truy vấn nào đã chạy."""


@dataclass(frozen=True)
class Session:
    tenant: str
    role: str


def validate(call):
    """Kiểm schema: đúng tên công cụ, đủ khóa bắt buộc, không khóa lạ, đúng kiểu và định dạng."""
    if not isinstance(call, dict) or set(call) != {'tool', 'args'}:
        raise ToolError('Lời gọi phải có đúng hai khóa tool và args.')
    tool, args = call['tool'], call['args']
    if tool not in SCHEMAS:
        raise ToolError(f'Công cụ không có trong danh sách cho phép: {tool!r}')
    if not isinstance(args, dict):
        raise ToolError('args phải là object.')
    spec = SCHEMAS[tool]
    keys = set(args)
    if not spec['required'] <= keys or keys - spec['required'] - spec['optional']:
        raise ToolError(f'Tham số của {tool} phải gồm {sorted(spec["required"])}, '
                        f'tùy chọn {sorted(spec["optional"])}.')
    for k, v in args.items():
        if not isinstance(v, str):
            raise ToolError(f'{k} phải là chuỗi.')
    if 'metric' in args and args['metric'] not in METRICS:
        raise ToolError(f'Chỉ số không có trong danh mục: {args["metric"]!r}')
    if 'by' in args and args['by'] not in ('source', 'owner'):
        raise ToolError('by chỉ nhận source hoặc owner.')
    for k in ('month', 'other_month'):
        if k in args and not re.fullmatch(MONTH, args[k]):
            raise ToolError(f'{k} phải có dạng YYYY-MM.')
    if 'as_of' in args:
        if not re.fullmatch(DAY, args['as_of']):
            raise ToolError('as_of phải có dạng YYYY-MM-DD.')
        try:
            date.fromisoformat(args['as_of'])
        except ValueError:
            raise ToolError('as_of không phải ngày hợp lệ.') from None
        if args['as_of'] < args['month'] + '-01':
            raise ToolError('Ngày chốt trước đầu kỳ.')
    return tool, args


def group_of(tool, args):
    return METRICS[args['metric']][0] if 'metric' in args else GROUP[tool]


def authorize(session, tool, args):
    if session.tenant not in TENANTS:
        raise ToolError('Phiên không gắn với doanh nghiệp nào.')
    if group_of(tool, args) not in ROLES.get(session.role, set()):
        raise PermissionError(f'Vai trò {session.role} không được xem nhóm {group_of(tool, args)}.')


def _report(session, month, as_of=None):
    from metrics_v1 import monthly_report
    db = TENANTS[session.tenant]
    if not Path(db).exists():
        raise FileNotFoundError(f'Chưa có CSDL của tenant {session.tenant}: chạy python3 crm_tenants.py setup')
    return monthly_report(db, month, as_of)


def _value(report, metric):
    a, b = METRICS[metric][1]
    return report[a][b]


def execute(session, call):
    """Kiểm schema, kiểm quyền, rồi mới chạy. Trả dict có nguồn, kỳ, ngày chốt và đối soát."""
    tool, args = validate(call)
    authorize(session, tool, args)
    if tool == 'compare':
        a, b = _report(session, args['month']), _report(session, args['other_month'])
        va, vb = _value(a, args['metric']), _value(b, args['metric'])
        diff = None
        if va is not None and vb is not None:
            diff = str(round(float(va) - float(vb), 2)) if METRICS[args['metric']][2] == '%' else va - vb
        return dict(tool=tool, metric=args['metric'], values={a['period']: va, b['period']: vb},
                    difference=diff, unit=METRICS[args['metric']][2],
                    through={a['period']: a['through'], b['period']: b['through']},
                    version=a['definitions_version'], audit=all(a['audit'].values()) and all(b['audit'].values()))
    r = _report(session, args['month'], args.get('as_of'))
    base = dict(tool=tool, period=r['period'], through=r['through'], as_of=r['cohort_as_of'],
                version=r['definitions_version'], audit=all(r['audit'].values()))
    if tool == 'kpi':
        return dict(base, metric=args['metric'], value=_value(r, args['metric']), unit=METRICS[args['metric']][2])
    if tool == 'breakdown':
        return dict(base, by=args['by'], rows=r['crm']['by_' + args['by']])
    return dict(base, aging_vnd=r['finance']['aging_vnd'])


def vnd(n):
    return f'{n:,}'.replace(',', '.') + ' VND'


def render(result):
    """Câu trả lời tiếng Việt chỉ từ dữ liệu trả về: không tính thêm, không diễn giải."""
    src = (f"Nguồn: SQL định sẵn (cohort.sql, balances.sql), định nghĩa {result['version']}, "
           f"đối soát {'đạt' if result['audit'] else 'KHÔNG đạt'}.")
    if result['tool'] == 'compare':
        label, unit = METRICS[result['metric']][3], result['unit']
        fmt = (lambda v: 'N/A' if v is None else vnd(v)) if unit == 'VND' else (
            lambda v: 'N/A' if v is None else f'{v} {unit}'.replace(' %', '%'))
        parts = [f'{p} (đến {result["through"][p]}): {fmt(v)}' for p, v in result['values'].items()]
        d = result['difference']
        return (f'{label}: ' + '; '.join(parts) + '. Chênh lệch: ' +
                ('N/A' if d is None else (vnd(d) if unit == 'VND' else f'{d} {unit}'.replace(' %', '%'))) + '.\n' + src)
    head = f"Kỳ {result['period']}, đến hết {result['through']}, ngày chốt {result['as_of']}."
    if result['tool'] == 'kpi':
        v, unit = result['value'], result['unit']
        shown = 'N/A' if v is None else (vnd(v) if unit == 'VND' else f'{v} {unit}'.replace(' %', '%'))
        return f"{METRICS[result['metric']][3]}: {shown}. {head}\n{src}"
    if result['tool'] == 'breakdown':
        key = result['by']
        rows = '; '.join(f"{r[key]}: {r['leads']} lead, {r['won']} thắng, "
                         f"{'N/A' if r['cohort_win_rate_percent'] is None else r['cohort_win_rate_percent'] + '%'}"
                         for r in result['rows'])
        return f"Theo {'kênh nguồn' if key == 'source' else 'nhân viên phụ trách'}: {rows or 'không có lead'}. {head}\n{src}"
    names = dict(current='Chưa quá hạn', days_1_30='1–30 ngày', days_31_60='31–60 ngày',
                 days_61_90='61–90 ngày', days_91_plus='Trên 90 ngày')
    return 'Tuổi nợ: ' + '; '.join(f'{names[k]}: {vnd(v)}' for k, v in result['aging_vnd'].items()) + f'. {head}\n{src}'
