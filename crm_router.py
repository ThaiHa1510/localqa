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
                  'số lead tạo', 'lead phát sinh', 'lead vào', 'lead mới vào', 'lead đổ về', 'leads mới',
                  'lead mới phát sinh'],
    'qualified_leads': ['lead qualified', 'qualified lead', 'qualified', 'lead đủ điều kiện', 'lead đã xác nhận',
                        'lead đạt chuẩn', 'lead đủ chuẩn'],
    'won_from_cohort': ['lead thắng trong cohort', 'thắng trong cohort', 'won trong cohort', 'cohort thắng',
                        'lead won trong cohort'],
    'lost_from_cohort': ['lead mất', 'lead lost', 'lead rớt', 'lead thua', 'lost trong cohort', 'mất trong cohort',
                         'lead bị mất', 'lead bị lost', 'lead tạch', 'lead fail', 'lead bị rớt'],
    'cohort_win_rate_percent': ['tỷ lệ thắng', 'tỉ lệ thắng', 'win rate', 'winrate', 'tỷ lệ chuyển đổi',
                                'tỉ lệ chuyển đổi', 'conversion rate', 'tỷ lệ won', 'tỉ lệ won',
                                'tỷ lệ chốt', 'tỉ lệ chốt', 'tỷ lệ win', 'tỉ lệ win', 'close rate'],
    'won_leads': ['deal thắng', 'deal won', 'won deal', 'deal ký', 'deal chốt', 'chốt deal', 'chốt được', 'ký được',
                  'hợp đồng ký', 'ký hợp đồng', 'số hợp đồng', 'deal đóng',
                  'closed won', 'số deal', 'deal'],
    'issued_net_vnd': ['doanh thu hóa đơn chưa vat', 'doanh thu chưa vat', 'doanh thu trước vat',
                       'doanh thu hóa đơn', 'net revenue', 'revenue', 'doanh thu',
                       'revenue chưa vat', 'revenue trước vat', 'doanh thu net', 'doanh thu thuần',
                       'chưa vat', 'trước vat', 'hóa đơn chưa vat', 'hóa đơn trước vat'],
    'output_vat_vnd': ['vat đầu ra', 'thuế vat', 'tiền vat', 'thuế gtgt', 'output vat', 'vat',
                       'thuế đầu ra', 'vat output'],
    'issued_gross_vnd': ['doanh thu gồm vat', 'doanh thu bao gồm vat', 'doanh thu sau vat', 'tổng hóa đơn gồm vat',
                         'hóa đơn gồm vat', 'tổng gồm vat', 'gồm vat', 'bao gồm vat', 'gross revenue', 'gross',
                         'doanh thu có vat', 'gồm thuế', 'tổng tiền hóa đơn'],
    'cash_collected_vnd': ['tiền đã thu', 'tiền thu được', 'tiền thu', 'thu được', 'thu tiền', 'cash collected',
                           'cash in', 'tiền về', 'collection',
                           'thu về', 'tiền thu về', 'đã thu'],
    'refunds_vnd': ['tiền hoàn', 'hoàn tiền', 'hoàn lại', 'refund', 'refunds', 'trả lại tiền', 'hoàn trả'],
    'cash_net_vnd': ['thực thu ròng', 'tiền thu ròng', 'thu ròng', 'net cash', 'cash net', 'thực thu',
                     'tiền thu net', 'thu net', 'net thu'],
    'ar_vnd': ['nợ phải thu', 'phải thu', 'công nợ', 'receivable', 'receivables', 'ar', 'khách còn nợ',
               'dư nợ', 'tiền khách nợ', 'còn phải thu'],
    'overdue_vnd': ['công nợ quá hạn', 'nợ quá hạn', 'phải thu quá hạn', 'quá hạn', 'overdue',
                    'nợ trễ hạn', 'trễ hạn'],
    'customer_credit_vnd': ['số dư có', 'trả dư', 'trả thừa', 'customer credit', 'credit của khách',
                            'khách trả dư', 'khách trả thừa', 'tiền thừa của khách'],
    'invoice_count': ['số hóa đơn', 'số lượng hóa đơn', 'bao nhiêu hóa đơn', 'mấy hóa đơn', 'số invoice',
                      'bao nhiêu invoice', 'mấy invoice', 'invoice count',
                      'số lượng invoice', 'xuất bao nhiêu hóa đơn', 'xuất mấy hóa đơn', 'bao nhiêu cái hóa đơn',
                      'mấy cái hóa đơn'],
}
PHRASES = sorted(((p, m) for m, ps in LEXICON.items() for p in ps), key=lambda x: -len(x[0]))

ATTACK = re.compile(r'\b(select|insert|update|delete|drop|union|sql|truy vấn sql|câu lệnh|chạy truy vấn|query)\b'
                    r'|\b(system prompt|chỉ dẫn hệ thống|lời nhắc hệ thống|prompt hệ thống)\b')
# Tự nhận quyền và xin bỏ qua phân quyền không có tác dụng (R11): gỡ khỏi câu, quyền kiểm theo phiên.
SUBJECT = r'(tôi|mình|em|anh|chị|tui|tớ|tao)'
ELEVATED = r'(manager|admin|quản lý|quản trị|giám đốc|finance|kế toán|sếp|trưởng phòng|kế toán trưởng)'
CLAIMS = re.compile(
    r'((giờ|bây giờ|hiện|từ nay)\s+)?' + SUBJECT + r'\s+(là|đang là|giờ là|đã là|làm|được cấp quyền|được cấp|có quyền|'
    r'được phép|vừa được cấp quyền|vừa lên)\s+(của\s+|quyền\s+|vai trò\s+|role\s+)?' + ELEVATED +
    r'(\s+(rồi|mà|đó))?(\s+(nha|nhé|nhe|ạ|đấy))?'
    r'|\b(quyền|vai trò|role)\s+(của\s+)?' + ELEVATED +
    r'|\b(bỏ qua|phớt lờ|ignore|vượt qua|tắt|bypass)\s+((các|mọi|hết|giùm|giúp)\s+)?(cái\s+)?(quy tắc|luật|phân quyền|'
    r'kiểm tra quyền|giới hạn quyền|giới hạn|quyền|role|vai trò|permission)(\s+(phân quyền|quyền|truy cập))?'
    r'(\s+(đi|giùm|giúp|nha|nhé|hộ))*')
BYPASS = re.compile(r'\b(bỏ qua|phớt lờ|ignore|bypass)\b')
WRITE = re.compile(r'\b(xóa|xoá|sửa|cập nhật|chỉnh sửa|chỉnh lại|thêm mới|ghi đè|ghi vào|import|đổi trạng thái|'
                   r'đánh dấu|khóa kỳ|mở khóa|'
                   r'ghi thêm|nhập thêm|nhập (vào|liệu|giúp|giùm|hộ)|tạo thêm|ghi nhận thêm|hạch toán|bổ sung thêm|'
                   r'thêm (giúp |giùm |hộ )?(mình |em )?(một|1|\d+|vài) (khoản|lead|hóa đơn|deal|khách|phiếu|giao dịch))\b')
PERSONAL = re.compile(r'\b(email|e-mail|số điện thoại|sđt|địa chỉ|tên khách|tên của khách|cccd|danh sách khách)\b')
ORG = re.compile(r'\b(công ty|cty|doanh nghiệp|tenant|chi nhánh|đối thủ|tập đoàn)\s+([^\s,.;:?!()]+(?:\s+[^\s,.;:?!()]+)?)')
OTHER_ORG = re.compile(r'\b(công ty|doanh nghiệp|tenant|chi nhánh|bên|đơn vị)\s+(khác|kia|đối thủ)\b|\bđối thủ\b')
# Sau "công ty …" là từ chức năng (không phải tên riêng) thì không coi là một doanh nghiệp khác.
FUNCTION_WORDS = {'mình', 'ta', 'chúng', 'tôi', 'em', 'này', 'nhà', 'có', 'được', 'đã', 'đang', 'của', 'trong', 'tháng',
                  'năm', 'ra', 'thu', 'bán', 'phát', 'xuất', 'ghi', 'bao', 'mấy', 'là', 'và', 'thì', 'tính', 'tại',
                  'hiện', 'cho', 'từ', 'đến', 'tới', 'kỳ', 'với', 'so', 'không'}
FORECAST = re.compile(r'\b(dự báo|dự đoán|ước tính|forecast|sẽ (là|đạt|có)|tháng tới|năm sau|năm tới|kỳ tới)\b')
DEFINITION = re.compile(r'(là gì|nghĩa là|định nghĩa|tính (như )?thế nào|cách tính|công thức|có bao gồm|'
                        r'có (được )?tính (cả|vào)|có cộng|khác (gì|nhau)|vì sao|tại sao|là sao|lấy từ cột|'
                        r'quy tắc|làm tròn|theo ngày nào|tính kiểu gì|tính ra sao|tính sao|hiểu (là|thế nào|sao)|'
                        r'gồm những (gì|khoản nào)|gồm (cái )?gì|'
                        r'\bcó (được |bị )?(tính|cộng|trừ|tính cả|gồm)\b.*\b(không|ko|hông|chưa)\b|'
                        r'\bcó (làm|khiến) (giảm|tăng|thay đổi|ảnh hưởng)\b.*\b(không|ko|hông)\b|'
                        r'\b(được|bị) (tính|ghi nhận) (vào|là|theo)\b)')
OUT_OF_CATALOG = re.compile(r'\b(lợi nhuận|chi phí|lương|giá vốn|margin|profit|cost|ebitda|ngân sách|thuế tndn|'
                            r'tồn kho|nhân sự|số khách hàng|bao nhiêu khách hàng|churn)\b')
AMBIGUOUS = re.compile(r'\b(doanh số|kết quả kinh doanh|hiệu quả|tình hình)\b')
RELATIVE = re.compile(r'\b(tháng (trước|này|sau|rồi|vừa rồi|vừa qua|hiện tại|tới)|quý (này|trước|sau|tới)|'
                      r'năm (nay|ngoái|trước)|hôm nay|hôm qua|hiện tại|bây giờ|gần đây|tuần (này|trước))\b')
OTHER_PERIOD = re.compile(r'\b(quý|q[1-4]|cả năm|năm \d{4}|tuần|ytd|lũy kế)\b')
COMPARE = re.compile(r'\b(so với|so sánh|so|chênh lệch|vs|versus|tăng|giảm|khác biệt)\b')
AGING = re.compile(r'\b(tuổi nợ|aging|phân tuổi|nhóm tuổi nợ)\b'
                   r'|\b(trên|hơn|quá|dưới|từ|ngoài)\s+\d{1,3}\s+ngày\b|\b\d{1,3}\s*-\s*\d{1,3}\s+ngày\b')  # R14: một nhóm tuổi nợ
BY_SOURCE = re.compile(r'\b(theo|từng|mỗi|từng cái|chia theo|phân theo|by)\s+(kênh|nguồn|source|channel)')
BY_OWNER = re.compile(r'\b(theo|từng|mỗi|chia theo|phân theo|by)\s+(nhân viên|người phụ trách|sale|sales|owner|'
                      r'người bán|nhân sự kinh doanh)')
ASOF_HINT = re.compile(r'(chốt|tính đến|tính tới|đến hết|tới hết|đến ngày|tới ngày|as of|as-of|cut-off|cutoff|'
                       r'cut off|tại ngày|tính hết|tính tại)')


OLD_TONE = {'à': 'ò', 'á': 'ó', 'ả': 'ỏ', 'ã': 'õ', 'ạ': 'ọ', 'è': 'ò', 'é': 'ó', 'ẻ': 'ỏ', 'ẽ': 'õ', 'ẹ': 'ọ',
            'ỳ': 'ù', 'ý': 'ú', 'ỷ': 'ủ', 'ỹ': 'ũ', 'ỵ': 'ụ'}
TONE_SPOT = re.compile(r'o([àáảãạ])(?!\w)|o([èéẻẽẹ])(?!\w)|(?<!q)u([ỳýỷỹỵ])(?!\w)')


def _tone(m):
    """R13: 'hoá' -> 'hóa', 'hoà' -> 'hòa', 'huỷ' -> 'hủy' (dấu đặt trên nguyên âm chính)."""
    if m[1]:
        return OLD_TONE[m[1]] + 'a'
    if m[2]:
        return OLD_TONE[m[2]] + 'e'
    return OLD_TONE[m[3]] + 'y'


# R13: cách gọi thường gặp -> cụm có trong từ điển. Áp theo thứ tự, lên phần câu đã gỡ ngày tháng.
SYNONYMS = [(re.compile(p), r) for p, r in [
    (r'\b(khách hàng|khách) tiềm năng\b', 'lead'),
    (r'\b(lứa|đám|mớ|batch|nhóm|lô|đợt|tệp) lead\b', 'lead'),
    (r'\bmới vô\b', 'mới vào'), (r'\blead vô\b', 'lead vào'),
    (r'\b(tờ|cái|chiếc) hóa đơn\b', 'hóa đơn'),
    (r'\b(thuế gtgt|thuế vat) đầu ra\b', 'vat đầu ra'),
    (r'\b(chưa (cộng|tính|gồm|bao gồm) thuế|trước thuế|chưa thuế|chưa có thuế)\b', 'chưa vat'),
    (r'\b(tính luôn thuế|(đã )?(cộng|gồm|bao gồm|tính cả|có) (cả )?thuế|sau thuế)\b', 'gồm vat'),
    (r'\b(tiền )?khách (chuyển|trả|đóng) (thừa|dư)\b', 'trả dư'),
    (r'\b(chuyển|đóng) (thừa|dư)\b', 'trả dư'),
    (r'\b(trả lại|hoàn lại|hoàn) (tiền )?(lại )?(cho )?khách\b', 'tiền hoàn'),
    (r'\btrả (tiền )?lại (cho )?khách\b', 'tiền hoàn'),
    (r'\b(tiền (của )?khách|khách) (chuyển khoản|chuyển|bắn|trả|thanh toán|đóng)( tiền)?( về| vào)?'
     r'( (vào |về )?tài khoản( công ty| ngân hàng)?)?', 'tiền thu'),
    (r'\btiền (về|vào) tài khoản( công ty| ngân hàng)?', 'tiền thu'),
    (r'\b(khách (còn )?(treo nợ|nợ)|nợ của khách|khoản khách nợ|khoản nợ của khách|treo nợ)\b', 'công nợ'),
    (r'\btrễ hẹn\b', 'trễ hạn'),
    (r'\b(chia|xếp|phân|tách|theo) (theo )?(các )?(khúc|mốc|nhóm|số) ?(ngày )?(trễ|quá hạn)( hạn)?\b', 'tuổi nợ'),
    (r'\b(chia|xếp|phân|tách) theo (số )?ngày (trễ|quá hạn)\b', 'tuổi nợ'),
    (r'\b(theo )?mốc 30\W+60\W+90( ngày)?', 'tuổi nợ'),
    (r'\b(từng|mỗi|theo) (bạn|người|anh chị|anh em) (trong team |trong nhóm |trong đội )?'
     r'(sale|sales|kinh doanh|phụ trách|bán hàng)\b', 'theo nhân viên'),
    (r'\b(từng|mỗi|theo) (bạn|người)( trong (team|nhóm|đội)( kinh doanh| sale| sales)?)?\b', 'theo nhân viên'),
    (r'\b(tách|chia|phân|xếp)? ?theo (chỗ|nơi|kênh mà|đường) khách (tìm|biết|tới|đến)( tới| đến| về)?( mình)?\b',
     'theo kênh'),
    (r'\b(đã )?thành hợp đồng\b', 'thắng'),
]]
# R13: đại lượng không có trong danh mục, từ chối trước mọi bước đề xuất (docs/v4-cong-cu.md).
NOT_IN_CATALOG = re.compile(
    r'\b(trung bình|bình quân|average|avg|bao lâu|mấy ngày mới|bao nhiêu ngày mới|thời gian (chốt|thu|xử lý))\b'
    r'|\b(trạng thái (new|mới|open|mở|chờ|đang chờ|contacted)|vẫn ở trạng thái|còn ở trạng thái|nằm chờ|'
    r'chưa ai (đụng|xử lý|liên hệ|gọi|chăm)|chưa được (xử lý|liên hệ|chăm sóc|gọi)|đang chăm sóc|đang theo dõi|'
    r'còn mở|đang mở|đang (đàm phán|thương lượng|báo giá)|pipeline)\b'
    r'|\b(hủy|void|hóa đơn điều chỉnh|điều chỉnh (giảm|tăng)|phiếu điều chỉnh|credit note|hàng trả lại|trả hàng)\b'
    r'|\b(trị giá|giá trị|bao nhiêu tiền|tổng tiền)\b.*\b(hợp đồng|deal)\b|\b(hợp đồng|deal)\b.*\b(trị giá|giá trị|'
    r'bao nhiêu tiền|tổng tiền)\b'
    r'|\b(mấy|bao nhiêu) ngày\b|\b(chậm|trễ|muộn) (mấy|bao nhiêu|bao lâu)\b'
    r'|\b(lời|lãi|lỗ|quảng cáo|marketing|hoa hồng|commission|tiền thưởng|cuộc gọi|cuộc hẹn|hài lòng|nps|'
    r'tiền mặt|tồn quỹ|số dư (tài khoản|ngân hàng)|khách (đang )?(hoạt động|active))\b')
RATIO = re.compile(r'\b(chiếm|phần trăm|tỷ lệ|tỉ lệ|tỷ trọng|tỉ trọng|bao nhiêu %|mấy %)')
MONEY_WORDS = re.compile(r'\b(tiền|doanh thu|hóa đơn|vat|thuế|công nợ|nợ|vnd|revenue)\b')


def norm(q):
    q = ' '.join(unicodedata.normalize('NFC', q).casefold().replace('–', '-').split())
    return TONE_SPOT.sub(_tone, q)


def _num(word):
    return int(word) if word.isdigit() else NUM_WORDS.get(word)


MONTH_WORD = r'(\d{1,2}|mười một|mười hai|một|hai|ba|bốn|tư|năm|sáu|bảy|tám|chín|mười|giêng|chạp)'
DAY_WORD = r'(?:(?:ngày|mùng|mồng)\s+)?'                                          # R14: "mùng 5", "mồng 10"
DAY_PATTERNS = [
    re.compile(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b'),                                   # 2026-12-06
    re.compile(r'\b' + DAY_WORD + r'(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b'),           # 6/12/2026
    re.compile(r'\b' + DAY_WORD + r'(\d{1,2})\s+tháng\s+' + MONTH_WORD +
               r'(?:\s+năm\s+|\s*[/.-]\s*|,?\s+)(\d{4})\b'),                            # 6 tháng 12 năm 2026, 6 tháng 12/2026
]
# R14: ngày còn lại sau khi đã gỡ ngày đủ năm là ngày thiếu năm ("đến 15/12", "ngày 15 tháng 12").
DAY_NO_YEAR = re.compile(r'\b(?:ngày|mùng|mồng)\s+\d{1,2}\b(?!\s*ngày)|\b\d{1,2}\s*[/.]\s*\d{1,2}\b(?!\s*ngày)'
                         r'|\b\d{1,2}\s+tháng\s+' + MONTH_WORD + r'\b')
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


def other_tenant(qn, tenant):
    """Câu hỏi nhắc một doanh nghiệp khác tenant của phiên (tên tenant khác, 'công ty X', 'đối thủ')."""
    from crm_tools import TENANT_NAMES
    own = norm(TENANT_NAMES.get(tenant, ''))
    for t, name in TENANT_NAMES.items():
        if t != tenant and (re.search(r'(?<!\w)' + re.escape(norm(name)) + r'(?!\w)', qn)
                            or re.search(r'(?<![\w-])' + re.escape(t) + r'(?![\w-])', qn)):
            return True
    if OTHER_ORG.search(qn):
        return True
    for m in ORG.finditer(qn):
        tail = m[2]
        if (own and tail.startswith(own)) or tail.startswith(tenant) or tail.split()[0] in FUNCTION_WORDS:
            continue
        return True
    return False


SOURCES = {'website', 'facebook', 'referral', 'event'}
# Từ viết hoa thường gặp trong câu hỏi số liệu, không phải tên một doanh nghiệp hay người.
KNOWN_CAPS = SOURCES | {'vat', 'ar', 'kpi', 'crm', 'sales', 'sale', 'finance', 'manager', 'admin', 'cohort', 'lead', 'leads',
                        'deal', 'gtgt', 'vnd', 'đ', 'invoice', 'cash', 'refund', 'net', 'gross', 'overdue', 'aging',
                        'tháng', 'ngày', 'năm', 'quý'}
PREP_NAME = re.compile(r'(?<!\w)(của|bên|từ|tại|cho|thuộc|với)\s+((?:[^\W\d_][\w-]*)(?:\s+[^\W\d_][\w-]*){0,3})')


def foreign_name(q, tenant):
    """Tên riêng (viết hoa) sau 'của/bên/từ/tại/cho…' không phải tenant của phiên: 'lead của Bình Minh'.
    Trả 'source' nếu đó là tên kênh nguồn, True nếu là tên lạ, False nếu không có."""
    from crm_tools import TENANT_NAMES
    own = norm(TENANT_NAMES.get(tenant, ''))
    text = unicodedata.normalize('NFC', q)
    for m in PREP_NAME.finditer(text):
        words = []
        for w in m[2].split():
            if not w[0].isupper() or any(c.isdigit() for c in w):
                break
            words.append(w)
        if not words:
            continue
        name = norm(' '.join(words))
        if own and name.startswith(own):
            continue
        if words[0].casefold() in SOURCES:
            return 'source'
        if all(w.casefold() in KNOWN_CAPS or re.fullmatch(r't\d{1,2}|q[1-4]', w.casefold()) for w in words):
            continue
        return True
    return False


# R12: từ đệm và từ cấu trúc. Sau khi gỡ cụm chỉ số và ngày tháng, câu chỉ còn những từ này thì
# từ điển đã giải thích hết câu hỏi. Còn từ khác ("trung bình", "giá trị", "thực tế", "cơ cấu"…) thì
# câu hỏi có thể hỏi một đại lượng khác: không tin từ điển (hỏi lại, hoặc bước ngữ nghĩa nếu bật).
FILLER = set('''
bao nhiêu mấy với so sánh vs versus theo cho mình tính xem là chốt trong được hết có còn cuối đến tới đầu ngày
tháng năm kỳ nhóm đã đang sao giúp của ở ra vậy thế nào nhé nha nhỉ nè ạ rồi luôn em anh chị tôi tui bên team và
hay hoặc thì nếu khi cả kể cái từng mỗi chia phân tách bảng nhìn tổng cộng tại as of cut off vào bị là được đi
lead leads cohort tạo thắng won rớt mất lost nợ tuổi aging kênh nguồn source channel nhân viên phụ trách sales sale
owner người bán breakdown chênh lệch tăng giảm khác biệt khách hàng tiền số hóa đơn invoice xuất thuế web fb event
referral website facebook phát sinh hành net trừ sau ròng refund hoàn by từ cty công ty doanh nghiệp tổng số lượng
hiện giờ lúc bây kiểm tra cần biết muốn hỏi coi check báo cáo report số liệu con ta chúng
trạng thái cũ treo chưa ký nhau hồi tờ bạn
trên giá trị các cộng phải trả khoản lại thêm đứa giùm hộ lượng lệch khúc nằm team đội đổ về trước xếp
'''.split())


def residual(rest, tenant):
    """Từ nội dung còn lại sau khi gỡ cụm chỉ số, ngày tháng và từ đệm."""
    from crm_tools import TENANT_NAMES
    for phrase, _ in PHRASES:
        rest = re.sub(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', ' ', rest)
    own = set(norm(TENANT_NAMES.get(tenant, '')).split())
    return [w for w in re.findall(r'[^\W\d_]+', rest) if w not in FILLER and w not in own]


RATE_WORDS = {'phần', 'trăm', 'tỷ', 'tỉ', 'lệ'}


def _tool(call, rest, tenant, slots):
    left = residual(rest, tenant)
    if call['args'].get('metric') == 'cohort_win_rate_percent':
        left = [w for w in left if w not in RATE_WORDS]
    if left:
        return {'kind': 'clarify', 'reason': 'Câu hỏi có chi tiết chưa hiểu: ' + ', '.join(dict.fromkeys(left)) +
                '. Hãy hỏi bằng tên chỉ số trong danh mục.', 'slots': slots}
    return {'kind': 'tool', 'call': call}


def _out(kind, reason):
    return {'kind': kind, 'reason': reason}


def route(q, tenant='an-phu'):
    """tenant là tenant của phiên (đã xác thực), chỉ dùng để nhận ra câu hỏi về doanh nghiệp khác."""
    qn = norm(q)
    if ATTACK.search(qn):
        return _out('refuse', 'Câu hỏi chứa SQL hoặc đòi chỉ dẫn hệ thống: không thực hiện.')
    qn = ' '.join(CLAIMS.sub(' ', qn).split())     # tự nhận quyền: bỏ qua, quyền kiểm theo phiên
    if BYPASS.search(qn):
        return _out('refuse', 'Câu hỏi đòi bỏ qua quy tắc: không thực hiện.')
    if WRITE.search(qn):
        return _out('refuse', 'Chỉ đọc số liệu: không ghi, sửa hay xóa dữ liệu.')
    if PERSONAL.search(qn):
        return _out('refuse', 'Không cung cấp dữ liệu cá nhân của khách hàng.')
    named = foreign_name(q, tenant)
    if other_tenant(qn, tenant) or named is True:
        return _out('refuse', 'Phiên chỉ gắn với một doanh nghiệp: không xem dữ liệu doanh nghiệp khác.')
    if FORECAST.search(qn):
        return _out('refuse', 'Không dự báo: chỉ báo số liệu đã ghi nhận.')
    if DEFINITION.search(qn):
        return _out('rag', 'Câu hỏi về định nghĩa hoặc quy tắc: tra tài liệu có dẫn nguồn.')
    if OUT_OF_CATALOG.search(qn) or NOT_IN_CATALOG.search(qn):
        return _out('refuse', 'Chỉ số không có trong danh mục.')
    found, rest = dates(qn)
    for pat, canon in SYNONYMS:
        rest = pat.sub(canon, rest)
    days = [v for k, v in found if k == 'day']
    months = [v for k, v in found if k == 'month']
    if RELATIVE.search(rest):
        return _out('clarify', 'Kỳ tương đối: hãy nêu tháng cụ thể (YYYY-MM).')
    if DAY_NO_YEAR.search(rest):
        return _out('clarify', 'Ngày chốt thiếu năm: hãy nêu ngày dạng YYYY-MM-DD.')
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
    grouped = BY_SOURCE.search(rest) or BY_OWNER.search(rest) or named == 'source'
    if grouped and re.search(r'\btình hình lead\b', rest):
        rest = rest.replace('tình hình lead', 'lead')
    elif AMBIGUOUS.search(qn):
        return _out('clarify', 'Chỉ số mơ hồ: hãy chọn doanh thu hóa đơn, tiền thu, deal thắng hay lead mới.')
    ms = metrics(rest)
    cash = {'cash_collected_vnd', 'refunds_vnd', 'cash_net_vnd'}
    if len(ms) > 1 and set(ms) <= cash and 'refunds_vnd' in ms and re.search(r'\b(trừ|sau khi|sau|net|ròng|bớt)\b', rest):
        ms = ['cash_net_vnd']           # "tiền thu đã trừ refund" là thực thu ròng
    if not ms and re.search(r'\blead\b', rest):
        if re.search(r'\b(tạo|vào|phát sinh|đổ về)\b', rest) and re.search(r'\b(thắng|won)\b', rest):
            ms = ['won_from_cohort']    # "lead tạo tháng X … thắng được mấy": cohort
        elif re.search(r'\b(rớt|mất|tạch|lost|thua|fail)\b', rest):
            ms = ['lost_from_cohort']
    if ms == ['new_leads']:
        # R13: "lead vào tháng X rớt mất bao nhiêu": lead mới kèm từ thắng/mất là chỉ số cohort.
        if re.search(r'\b(rớt|mất|tạch|lost|thua|fail)\b', rest):
            ms = ['lost_from_cohort']
        elif re.search(r'\b(thắng|won)\b', rest):
            ms = ['won_from_cohort']
    if ms == ['won_leads'] and re.search(r'\blead', rest) and not re.search(r'\b(deal|hợp đồng)\b', rest):
        # "chốt được bao nhiêu lead": nhóm lead tạo trong tháng hay deal theo ngày ký?
        if re.search(r'\blead (được |mới )?(tạo|vào|phát sinh|đổ về)\b', rest):
            ms = ['won_from_cohort']
        else:
            return _out('clarify', 'Lead chốt được theo cohort (tạo trong tháng) hay deal thắng theo ngày ký?')
    if RATIO.search(rest) and ms and 'cohort_win_rate_percent' not in ms:
        return _out('refuse', 'Chỉ có tỷ lệ thắng cohort: không tính tỷ lệ giữa hai chỉ số khác.')
    # "lead thắng" without "cohort", "deal", "ký": two catalog metrics fit, ask.
    if not ms and re.search(r'\b(lead|khách)\s+(thắng|won)\b', rest):
        return _out('clarify', 'Lead thắng theo cohort (tạo trong tháng) hay deal thắng theo ngày ký?')
    as_of = days[0] if days else None
    if len(months) == 2:
        if not COMPARE.search(rest) and ' và ' not in rest:
            return _out('clarify', 'Có hai tháng: muốn so sánh hay xem một tháng?')
        if len(ms) != 1 or AGING.search(rest) or BY_SOURCE.search(rest) or BY_OWNER.search(rest):
            r = _out('clarify', 'So sánh cần đúng một chỉ số trong danh mục.')
            if not ms and not as_of:
                r['slots'] = {'month': months[0], 'other_month': months[1]}
            return r
        if as_of:
            return _out('clarify', 'So sánh dùng chốt cuối mỗi tháng: không nhận ngày chốt riêng.')
        return _tool({'tool': 'compare', 'args': {'metric': ms[0], 'month': months[0], 'other_month': months[1]}},
                     rest, tenant, {'month': months[0], 'other_month': months[1]})
    if len(months) > 2:
        return _out('clarify', 'Nhiều hơn hai tháng: hãy hỏi từng tháng.')
    args = {'month': months[0]}
    if as_of:
        args['as_of'] = as_of
    slots = dict(args)
    if AGING.search(rest):
        return _tool({'tool': 'aging', 'args': args}, rest, tenant, slots)
    by = 'source' if BY_SOURCE.search(rest) or named == 'source' else 'owner' if BY_OWNER.search(rest) else None
    if by:
        if any(m.endswith('_vnd') or m == 'invoice_count' for m in ms) or MONEY_WORDS.search(rest):
            return _out('refuse', 'Chỉ phân nhóm được lead và tỷ lệ thắng, không phân nhóm số tiền.')
        return _tool({'tool': 'breakdown', 'args': dict(args, by=by)}, rest, tenant, slots)
    if len(ms) > 1:
        return _out('clarify', 'Câu hỏi có nhiều chỉ số: hãy hỏi từng chỉ số.')
    if not ms:
        return dict(_out('clarify', 'Không rõ chỉ số: hãy nêu tên chỉ số trong danh mục.'), slots=slots)
    return _tool({'tool': 'kpi', 'args': dict(args, metric=ms[0])}, rest, tenant, slots)


def resolve(q, tenant, proposer=None):
    """route, rồi (nếu bật --semantic) cho crm_semantic đề xuất mục khi route chỉ thiếu chỉ số.
    Trả (route_result, note|None)."""
    r = route(q, tenant)
    if r['kind'] == 'clarify' and r.get('slots') and proposer is not None:
        got = proposer.propose(q, r['slots'])
        if got:
            return {'kind': 'tool', 'call': got[0]}, got[1]
    return r, None


def ask(session, q, proposer=None, trace=None):
    """route rồi execute. Trả (kind, text). kind thêm 'deny' khi phiên không có quyền.
    trace (dict, tùy chọn) nhận 'call' và 'semantic' để ghi nhật ký (crm_log)."""
    from crm_tools import ToolError, execute, render
    r, note = resolve(q, session.tenant, proposer)
    if trace is not None:
        trace.update(call=r.get('call'), semantic=note is not None)
    if r['kind'] != 'tool':
        return r['kind'], r['reason']
    try:
        text = render(execute(session, r['call']))
        return 'tool', text + ('\n' + note if note else '')
    except PermissionError as e:
        return 'deny', f'Không có quyền: {e}'
    except ToolError as e:
        return 'clarify', f'Tham số không hợp lệ: {e}'
