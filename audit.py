import re

UNCERTAINTY = re.compile(r'\b(may|might|could|can|tiềm năng|có thể)\b', re.I)

def audit(ids,hits,docs,current):
    if docs!=current:
        return 'Nguồn đã thay đổi. Hãy hỏi lại.'
    if not ids or any(type(i)!=int or not 1<=i<=min(5,len(hits)) for i in ids):
        return 'Chưa đủ bằng chứng hoặc mã nguồn trích dẫn không hợp lệ.'
    # A passage with no numbers cannot contradict one that has them, so it is left out.
    numbers = {tuple(re.findall(r'\d+(?:[.,]\d+)?',docs[k][2])) for k in hits} - {()}
    if len(numbers)>1:
        return 'Các đoạn có số liệu khác nhau. Cần đối chiếu thủ công.\n'+ '\n'.join(
            f'{docs[k][0]}:{docs[k][1]}' for k in hits)
    answer = '\n'.join(f'[{p}:{n}] {s}' for p,n,s in (current[hits[i-1]] for i in dict.fromkeys(ids)))
    if UNCERTAINTY.search(answer):
        answer += '\nLưu ý: nguồn diễn đạt đây là khả năng hoặc tiềm năng, không phải kết quả được bảo đảm.'
    return answer
