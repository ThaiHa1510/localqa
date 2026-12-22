import re, unicodedata, hashlib
from urllib.parse import urlparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Vietnamese function words that carry no topic. Keep content words (tính, mỗi, sau khi...)
# out of this list: removing them would make different questions look identical.
STOP = set("""là có gì cho tôi biết bao lâu nhiêu nào được và của thì trong không mấy ở hay
bị cách theo thế ra sao những các một này đó với về khi nếu đã sẽ đang vào từ hãy
vậy chứ nhé ạ ai đâu""".split())

def tokens(s):
    return set(re.findall(r'\w+', unicodedata.normalize('NFC', s.lower()))) - STOP

def read_docs(folder):
    docs = {}
    for p in sorted(folder.rglob('*')):
        if p.is_symlink() or not p.is_file() or p.suffix.lower() not in ('.txt','.md'):
            continue
        for line, raw in enumerate(p.read_text(encoding='utf-8-sig').splitlines(),1):
            s = raw.strip()
            if not s:
                continue
            if len(s)>1500:
                raise ValueError(f'{p}:{line} vượt 1500 ký tự, hãy chia dòng.')
            name = str(p.relative_to(folder))
            key = hashlib.sha256(f'{name}\0{line}\0{s}'.encode()).hexdigest()
            docs[key] = (name,line,s)
    return docs

def safe_url(url):
    """Permit explicit public HTTPS sources only."""
    parsed = urlparse(url)
    host = (parsed.hostname or '').lower()
    if parsed.scheme != 'https' or not host or host in {'localhost', '127.0.0.1', '::1'}:
        return False
    return not re.fullmatch(r'[0-9.]+', host)


if __name__ == "__main__":
    from ingestion.cli import main
    main()
