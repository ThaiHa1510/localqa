"""Fetch and preserve web evidence for LocalQA.

The collector honors robots.txt and does not bypass authentication, rate limits,
or access controls. Web text always needs human approval before training.
"""
import argparse, hashlib, json, re, time
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from urllib import robotparser, request
from urllib.parse import urlparse

from processor import ROOT, safe_url

USER_AGENT = 'LocalQAResearch/1.0 (+local evidence collector)'
MAX_BYTES = 1_500_000

def allowed_by_robots(url):
    parsed = urlparse(url)
    robots = robotparser.RobotFileParser()
    robots.set_url(f'{parsed.scheme}://{parsed.netloc}/robots.txt')
    try:
        robots.read()
        return robots.can_fetch(USER_AGENT, url)
    except OSError:
        return False

def clean_html(raw):
    raw = re.sub(r'(?is)<(script|style|noscript)\b.*?>.*?</\1\s*>', ' ', raw)
    raw = re.sub(r'(?s)<[^>]+>', ' ', raw)
    return re.sub(r'\s+', ' ', unescape(raw)).strip()

def fetch(url):
    if not safe_url(url):
        raise ValueError('URL phải là HTTPS công khai, không phải localhost hoặc địa chỉ IP.')
    if not allowed_by_robots(url):
        raise ValueError('robots.txt không cho phép thu thập URL này, hoặc không đọc được robots.txt.')
    req = request.Request(url, headers={'User-Agent': USER_AGENT, 'Accept': 'text/html, text/plain'})
    with request.build_opener(request.ProxyHandler({})).open(req, timeout=30) as response:
        if response.status != 200:
            raise ValueError(f'HTTP {response.status}')
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError('Trang vượt giới hạn 1.5 MB.')
        kind = response.headers.get_content_type()
    text = body.decode('utf-8', errors='replace')
    return clean_html(text) if kind == 'text/html' else text.strip()

def save_evidence(url, output_dir):
    text = fetch(url)
    record = {'url': url, 'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
              'sha256': hashlib.sha256(text.encode()).hexdigest(), 'text': text}
    slug = re.sub(r'[^a-z0-9]+', '_', urlparse(url).netloc.lower()).strip('_')
    path = output_dir / f"{slug}_{record['sha256'][:12]}.json"
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    return path

def main():
    parser = argparse.ArgumentParser(description='Thu thập bằng chứng web có thể kiểm tra lại.')
    parser.add_argument('url', nargs='+')
    parser.add_argument('--out', type=Path, default=ROOT / 'evidence')
    parser.add_argument('--delay', type=float, default=2.0)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True)
    for index, url in enumerate(args.url):
        print(save_evidence(url, args.out))
        if index + 1 < len(args.url):
            time.sleep(max(0, args.delay))

if __name__ == '__main__':
    main()
