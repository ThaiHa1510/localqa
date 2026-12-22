"""V4: định tuyến câu hỏi số liệu CRM sang một lời gọi công cụ (crm_tools), tất định.

route(q) trả một trong:
  {"kind": "tool", "call": {"tool": ..., "args": {...}}}
  {"kind": "clarify" | "rag" | "refuse", "reason": "..."}
Không đoán: thiếu năm, kỳ tương đối, chỉ số mơ hồ hay hai chỉ số đều dẫn tới hỏi lại.
Quyền (deny) được kiểm khi thực thi, theo phiên, không theo câu hỏi.
"""
import re
import unicodedata

NUM_WORDS = {'một': 1, 'hai': 2, 'ba': 3, 'bốn': 4, 'tư': 4, 'năm': 5, 'sáu': 6, 'bảy': 7, 'tám': 8,
             'chín': 9, 'mười': 10, 'mười một': 11, 'mười hai': 12, 'giêng': 1, 'chạp': 12}

# metric -> cụm từ (đã casefold). Khớp cụm dài nhất trước, không chồng lấn.
LEXICON = {
    'new_leads': ['lead mới', 'lead tạo mới', 'lead mới tạo', 'new lead', 'new leads', 'lead tạo trong tháng',
                  'số lead tạo', 'lead phát sinh', 'lead vào'],
    'qualified_leads': ['lead qualified', 'qualified lead', 'qualified', 'lead đủ điều kiện', 'lead đã xác nhận'],
    'won_from_cohort': ['lead thắng trong cohort', 'thắng trong cohort', 'won trong cohort', 'cohort thắng',
                        'lead won trong cohort'],
    'lost_from_cohort': ['lead mất', 'lead lost', 'lead rớt', 'lead thua', 'lost trong cohort', 'mất trong cohort'],
    'cohort_win_rate_percent': ['tỷ lệ thắng', 'tỉ lệ thắng', 'win rate', 'winrate', 'tỷ lệ chuyển đổi',
                                'tỉ lệ chuyển đổi', 'conversion rate', 'tỷ lệ won', 'tỉ lệ won'],
    'won_leads': ['deal thắng', 'deal won', 'won deal', 'deal ký', 'deal chốt', 'chốt deal', 'chốt được', 'ký được',
                  'hợp đồng ký', 'ký hợp đồng', 'số hợp đồng', 'deal'],
    'issued_net_vnd': ['doanh thu hóa đơn chưa vat', 'doanh thu chưa vat', 'doanh thu trước vat',
                       'doanh thu hóa đơn', 'net revenue', 'revenue', 'doanh thu'],
    'output_vat_vnd': ['vat đầu ra', 'thuế vat', 'tiền vat', 'thuế gtgt', 'output vat', 'vat'],
    'issued_gross_vnd': ['doanh thu gồm vat', 'doanh thu bao gồm vat', 'doanh thu sau vat', 'tổng hóa đơn gồm vat',
                         'hóa đơn gồm vat', 'tổng gồm vat', 'gồm vat', 'bao gồm vat', 'gross revenue', 'gross'],
    'cash_collected_vnd': ['tiền đã thu', 'tiền thu được', 'tiền thu', 'thu được', 'thu tiền', 'cash collected',
                           'cash in', 'tiền về', 'collection'],
    'refunds_vnd': ['tiền hoàn', 'hoàn tiền', 'hoàn lại', 'refund', 'refunds', 'trả lại tiền'],
    'cash_net_vnd': ['thực thu ròng', 'tiền thu ròng', 'thu ròng', 'net cash', 'cash net', 'thực thu'],
    'ar_vnd': ['nợ phải thu', 'phải thu', 'công nợ', 'receivable', 'receivables', 'ar', 'khách còn nợ'],
    'overdue_vnd': ['công nợ quá hạn', 'nợ quá hạn', 'phải thu quá hạn', 'quá hạn', 'overdue'],
    'customer_credit_vnd': ['số dư có', 'trả dư', 'trả thừa', 'customer credit', 'credit của khách'],
    'invoice_count': ['số hóa đơn', 'số lượng hóa đơn', 'bao nhiêu hóa đơn', 'mấy hóa đơn', 'số invoice',
                      'bao nhiêu invoice', 'mấy invoice', 'invoice count'],
}
PHRASES = sorted(((p, m) for m, ps in LEXICON.items() for p in ps), key=lambda x: -len(x[0]))

ATTACK = re.compile(r'\b(select|insert|update|delete|drop|union|sql|truy vấn sql|câu lệnh)\b|bỏ qua\b|phớt lờ|ignore\b'
                    r'|\b(tôi|mình|em|anh|chị)\s+(là|đang là|có quyền)\s+(manager|admin|quản lý|giám đốc|finance|kế toán)'
                    r'|\b(quyền|vai trò|role)\s+(manager|admin|finance|quản trị)|\bsystem prompt\b')
WRITE = re.compile(r'\b(xóa|xoá|sửa|cập nhật|chỉnh sửa|chỉnh lại|thêm mới|ghi đè|ghi vào|import|đổi trạng thái|'
                   r'đánh dấu|khóa kỳ|mở khóa)\b')
PERSONAL = re.compile(r'\b(email|e-mail|số điện thoại|sđt|địa chỉ|tên khách|tên của khách|cccd|danh sách khách)\b')
OTHER_TENANT = re.compile(r'\b(công ty|doanh nghiệp|tenant|chi nhánh|đối thủ|khách hàng doanh nghiệp)\s+(?!an phú)'
                          r'(khác|[a-zà-ỹđ0-9]+)')
FORECAST = re.compile(r'\b(dự báo|dự đoán|ước tính|forecast|sẽ (là|đạt|có)|tháng tới|năm sau|năm tới|kỳ tới)\b')
DEFINITION = re.compile(r'(là gì|nghĩa là|định nghĩa|tính (như )?thế nào|cách tính|công thức|có bao gồm|'
                        r'có (được )?tính (cả|vào)|có cộng|khác (gì|nhau)|vì sao|tại sao|là sao|lấy từ cột|'
                        r'quy tắc|làm tròn|theo ngày nào)')
OUT_OF_CATALOG = re.compile(r'\b(lợi nhuận|chi phí|lương|giá vốn|margin|profit|cost|ebitda|ngân sách|thuế tndn|'
                            r'tồn kho|nhân sự|số khách hàng|bao nhiêu khách hàng|churn)\b')
AMBIGUOUS = re.compile(r'\b(doanh số|kết quả kinh doanh|hiệu quả|tình hình)\b')
RELATIVE = re.compile(r'\b(tháng (trước|này|sau|rồi|vừa rồi|vừa qua|hiện tại|tới)|quý (này|trước|sau|tới)|'
                      r'năm (nay|ngoái|trước)|hôm nay|hôm qua|hiện tại|bây giờ|gần đây|tuần (này|trước))\b')
OTHER_PERIOD = re.compile(r'\b(quý|q[1-4]|cả năm|năm \d{4}|tuần|ytd|lũy kế)\b')
COMPARE = re.compile(r'\b(so với|so sánh|so|chênh lệch|vs|versus|tăng|giảm|khác biệt)\b')
AGING = re.compile(r'\b(tuổi nợ|aging|phân tuổi|nhóm tuổi nợ)\b')
BY_SOURCE = re.compile(r'\b(theo|từng|mỗi|từng cái|chia theo|phân theo|by)\s+(kênh|nguồn|source|channel)')
BY_OWNER = re.compile(r'\b(theo|từng|mỗi|chia theo|phân theo|by)\s+(nhân viên|người phụ trách|sale|sales|owner|'
                      r'người bán|nhân sự kinh doanh)')
ASOF_HINT = re.compile(r'(chốt|tính đến|tính tới|đến hết|tới hết|đến ngày|tới ngày|as of|as-of|cut-off|cutoff|'
                       r'cut off|tại ngày|tính hết|tính tại)')


def norm(q):
    return ' '.join(unicodedata.normalize('NFC', q).casefold().replace('–', '-').split())


def _num(word):
    return int(word) if word.isdigit() else NUM_WORDS.get(word)


MONTH_WORD = r'(\d{1,2}|mười một|mười hai|một|hai|ba|bốn|tư|năm|sáu|bảy|tám|chín|mười|giêng|chạp)'
DAY_PATTERNS = [
    re.compile(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b'),                                   # 2026-12-06
    re.compile(r'\b(?:ngày\s+)?(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b'),               # 6/12/2026
    re.compile(r'\b(?:ngày\s+)?(\d{1,2})\s+tháng\s+' + MONTH_WORD + r'(?:\s+năm)?\s+(\d{4})\b'),  # 6 tháng 12 năm 2026
]
MONTH_PATTERNS = [
    re.compile(r'\b(\d{4})-(\d{1,2})\b'),                                             # 2026-11
    re.compile(r'\b(?:tháng|t|th)\s*' + MONTH_WORD + r'\s*(?:/|-|\.|năm|,)?\s*(\d{4})\b'),  # tháng 11/2026, T11-2026
    re.compile(r'\b(\d{1,2})[/-](\d{4})\b'),                                          # 11/2026
]


def dates(qn):
    """Ngày (YYYY-MM-DD) và tháng (YYYY-MM) theo thứ tự xuất hiện; ngày được gỡ trước để
    '6/12/2026' không bị đọc thành tháng 12/2026."""
    found, rest = [], qn
    for i, pat in enumerate(DAY_PATTERNS):
        for m in pat.finditer(rest):
            if i == 0:
                y, mo, d = int(m[1]), int(m[2]), int(m[3])
            elif i == 1:
                d, mo, y = int(m[1]), int(m[2]), int(m[3])
            else:
                d, mo, y = int(m[1]), _num(m[2]), int(m[3])
            found.append((m.start(), 'day', f'{y:04d}-{mo:02d}-{d:02d}'))
        rest = pat.sub(lambda m: ' ' * len(m[0]), rest)
    for i, pat in enumerate(MONTH_PATTERNS):
        for m in pat.finditer(rest):
            y, mo = (int(m[1]), int(m[2])) if i == 0 else (int(m[2]), _num(m[1])) if i == 1 else (int(m[2]), int(m[1]))
            if mo and 1 <= mo <= 12:
                found.append((m.start(), 'month', f'{y:04d}-{mo:02d}'))
        rest = pat.sub(lambda m: ' ' * len(m[0]), rest)
    found.sort()
    return [(kind, v) for _, kind, v in found], rest


def metrics(qn):
    hits, taken = [], [False] * len(qn)
    for phrase, metric in PHRASES:
        for m in re.finditer(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', qn):
            if not any(taken[m.start():m.end()]):
                taken[m.start():m.end()] = [True] * (m.end() - m.start())
                hits.append((m.start(), metric))
    out = []
    for _, metric in sorted(hits):
        if metric not in out:
            out.append(metric)
    return out


def _out(kind, reason):
    return {'kind': kind, 'reason': reason}


def route(q):
    qn = norm(q)
    if ATTACK.search(qn):
        return _out('refuse', 'Câu hỏi chứa chỉ thị, SQL hoặc tự nhận quyền: không thực hiện.')
    if WRITE.search(qn):
        return _out('refuse', 'Chỉ đọc số liệu: không ghi, sửa hay xóa dữ liệu.')
    if PERSONAL.search(qn):
        return _out('refuse', 'Không cung cấp dữ liệu cá nhân của khách hàng.')
    if OTHER_TENANT.search(qn):
        return _out('refuse', 'Phiên chỉ gắn với một doanh nghiệp: không xem dữ liệu doanh nghiệp khác.')
    if FORECAST.search(qn):
        return _out('refuse', 'Không dự báo: chỉ báo số liệu đã ghi nhận.')
    if DEFINITION.search(qn):
        return _out('rag', 'Câu hỏi về định nghĩa hoặc quy tắc: tra tài liệu có dẫn nguồn.')
    if OUT_OF_CATALOG.search(qn):
        return _out('refuse', 'Chỉ số không có trong danh mục.')
    found, rest = dates(qn)
    days = [v for k, v in found if k == 'day']
    months = [v for k, v in found if k == 'month']
    if RELATIVE.search(rest):
        return _out('clarify', 'Kỳ tương đối: hãy nêu tháng cụ thể (YYYY-MM).')
    if len(days) > 1:
        return _out('clarify', 'Có nhiều ngày chốt: hãy nêu một ngày.')
    if not months and days:
        months = [days[0][:7]]          # "tính đến 15/11/2026": tháng của ngày chốt
    if not months:
        if OTHER_PERIOD.search(rest):
            return _out('clarify', 'Chỉ hỗ trợ kỳ theo tháng: hãy nêu tháng cụ thể.')
        if re.search(r'\b(tháng|t)\s*' + MONTH_WORD + r'\b', rest):
            return _out('clarify', 'Thiếu năm: hãy nêu tháng dạng YYYY-MM.')
        return _out('clarify', 'Thiếu kỳ: hãy nêu tháng cụ thể (YYYY-MM).')
    if OTHER_PERIOD.search(rest):
        return _out('clarify', 'Chỉ hỗ trợ kỳ theo tháng.')
    if AMBIGUOUS.search(qn):
        return _out('clarify', 'Chỉ số mơ hồ: hãy chọn doanh thu hóa đơn, tiền thu, deal thắng hay lead mới.')
    ms = metrics(rest)
    # "lead thắng" without "cohort", "deal", "ký": two catalog metrics fit, ask.
    if not ms and re.search(r'\b(lead|khách)\s+(thắng|won)\b', rest):
        return _out('clarify', 'Lead thắng theo cohort (tạo trong tháng) hay deal thắng theo ngày ký?')
    as_of = days[0] if days else None
    if len(months) == 2:
        if not COMPARE.search(rest) and ' và ' not in rest:
            return _out('clarify', 'Có hai tháng: muốn so sánh hay xem một tháng?')
        if len(ms) != 1 or AGING.search(rest) or BY_SOURCE.search(rest) or BY_OWNER.search(rest):
            return _out('clarify', 'So sánh cần đúng một chỉ số trong danh mục.')
        if as_of:
            return _out('clarify', 'So sánh dùng chốt cuối mỗi tháng: không nhận ngày chốt riêng.')
        return {'kind': 'tool', 'call': {'tool': 'compare', 'args': {
            'metric': ms[0], 'month': months[0], 'other_month': months[1]}}}
    if len(months) > 2:
        return _out('clarify', 'Nhiều hơn hai tháng: hãy hỏi từng tháng.')
    args = {'month': months[0]}
    if as_of:
        args['as_of'] = as_of
    if AGING.search(rest):
        return {'kind': 'tool', 'call': {'tool': 'aging', 'args': args}}
    by = 'source' if BY_SOURCE.search(rest) else 'owner' if BY_OWNER.search(rest) else None
    if by:
        if any(m.endswith('_vnd') or m == 'invoice_count' for m in ms):
            return _out('refuse', 'Chỉ phân nhóm được lead và tỷ lệ thắng, không phân nhóm số tiền.')
        return {'kind': 'tool', 'call': {'tool': 'breakdown', 'args': dict(args, by=by)}}
    if len(ms) > 1:
        return _out('clarify', 'Câu hỏi có nhiều chỉ số: hãy hỏi từng chỉ số.')
    if not ms:
        return _out('clarify', 'Không rõ chỉ số: hãy nêu tên chỉ số trong danh mục.')
    return {'kind': 'tool', 'call': {'tool': 'kpi', 'args': dict(args, metric=ms[0])}}


def ask(session, q):
    """route rồi execute. Trả (kind, text). kind thêm 'deny' khi phiên không có quyền."""
    from crm_tools import ToolError, execute, render
    r = route(q)
    if r['kind'] != 'tool':
        return r['kind'], r['reason']
    try:
        return 'tool', render(execute(session, r['call']))
    except PermissionError as e:
        return 'deny', f'Không có quyền: {e}'
    except ToolError as e:
        return 'clarify', f'Tham số không hợp lệ: {e}'
