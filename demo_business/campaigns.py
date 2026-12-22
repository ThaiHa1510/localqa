"""Import non-identifying campaign counts. Derive grounded MLX prompts from SQL."""
import argparse, csv, hashlib, io, json, sys, zipfile
from pathlib import Path
from collections import Counter
from contextlib import closing
from datetime import date
from db_v1 import ROOT, DEFAULT, connect
from metrics_v1 import rate
sys.path.insert(0,str(ROOT.parent/'lora'))
from prompt import messages, REFUSAL

SAMPLE=ROOT/'open_data/bank_sample.csv'
MONTHS='jan feb mar apr may jun jul aug sep oct nov dec'.split()


def aggregate(src):
    raw=Path(src).read_bytes()
    if len(raw)>12000000:
        raise ValueError('Tệp quá lớn')
    for _ in range(2):
        if not raw.startswith(b'PK'):
            break
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            member=next((n for n in ('bank-full.csv','bank.zip') if n in archive.namelist()),None)
            if not member or archive.getinfo(member).file_size>12000000:
                raise ValueError('Cần bank-full.csv trong bank.zip')
            raw=archive.read(member)
    text=raw.decode('utf-8-sig')
    counts=Counter()
    if text.startswith('month,day,contacts,no,yes'):
        for r in csv.DictReader(io.StringIO(text)):
            key=tuple(int(r[k]) for k in ('month','day','contacts'))
            if (*key,0) in counts:
                raise ValueError('Trùng nhóm')
            for i,col in enumerate(('no','yes')):
                counts[(*key,i)]=int(r[col])
    else:
        reader=csv.DictReader(io.StringIO(text),delimiter=';')
        for r in reader:
            k=MONTHS.index(r['month'])+1,int(r['day']),int(r['campaign'])
            if r['y'] not in ('yes','no'):
                raise ValueError('Nhãn y không hợp lệ')
            counts[(*k,int(r['y']=='yes'))]+=1
    result=[]
    for k in sorted(set(key[:3] for key in counts)):
        date(2000,k[0],k[1])
        a,b=counts[(*k,0)],counts[(*k,1)]
        if k[2]<1 or min(a,b)<0 or a+b==0:
            raise ValueError('Số đếm không hợp lệ')
        result.append((*k,a,b))
    if not result:
        raise ValueError('Không có dữ liệu')
    return result


def install(db,src):
    rows=aggregate(src)
    if Path(src).resolve()==SAMPLE.resolve() and hashlib.sha256(SAMPLE.read_bytes()).hexdigest()!='e146253b68df908750bf1e843d2eded37ace88ad43ceb995c9ac2a06c29fcbb1':
        raise ValueError('Mẫu Bank Marketing không còn khớp bản V1')
    old=[tuple(r) for r in db.execute('SELECT * FROM campaign_counts ORDER BY month,day,contacts')]
    if old and old!=rows:
        raise ValueError('Đã có bộ khác. Dùng database V1 riêng để tránh trộn mẫu.')
    if not old:
        db.executemany('INSERT INTO campaign_counts VALUES(?,?,?,?,?)',rows)
    return dict(groups=len(rows),observations=sum(r[3]+r[4] for r in rows),yes=sum(r[4] for r in rows))


def summary(db):
    rows=db.execute("""SELECT min(contacts,3) band,sum(negatives+positives),sum(positives)
        FROM campaign_counts GROUP BY band ORDER BY band""")
    return [{'contacts':str(b) if b<3 else '3+', 'observations':n, 'yes':y,
             'subscription_percent':rate(y,n)} for b,n,y in rows]


def examples(db):
    # Split by day/month label, never put another contact band for that day in a different set.
    data=list(db.execute("""SELECT month,day,min(contacts,3) AS band,
        sum(positives+negatives) AS n,sum(positives) AS yes_count
        FROM campaign_counts GROUP BY month,day,band ORDER BY month,day,band"""))
    days=sorted(set((m,d) for m,d,*_ in data))
    if len(days)<5:
        raise ValueError('Cần ít nhất 5 nhóm ngày')
    hold=max(1,len(days)//6)
    out={'train':[],'valid':[],'test':[]}
    for m,d,b,n,y in data:
        split='test' if (m,d) in days[-hold:] else 'valid' if (m,d) in days[-2*hold:-hold] else 'train'
        label=f'{d:02}/{m:02}'
        calls=f'{b} lần' if b<3 else 'từ 3 lần'
        tag=f'nhóm {label}, liên hệ {calls}'
        facts=[(f'UCI222/{m:02}-{d:02}/{b}/{key}',f'Mẫu Bank Marketing, {tag} có {value}.')
               for key,value in [('total',f'{n} quan sát'),('yes',f'{y} đăng ký'),('rate',f'tỷ lệ đăng ký {rate(y,n)}%')]]
        for i,question in enumerate(('Số quan sát của','Bao nhiêu đăng ký thuộc','Tỷ lệ đăng ký của')):
            ordered=facts[(d+b)%3:]+facts[:(d+b)%3]
            answer=facts[i][1]+f' [{ordered.index(facts[i])+1}]'
            out[split].append({'messages':messages(f'{question} {tag}?',ordered,answer)})
        question=('Doanh thu VND của' if d%2 else 'Số khách hàng duy nhất của')
        out[split].append({'messages':messages(f'{question} {tag}?',facts,REFUSAL)})
    return out


def export(db,dest,src,stats):
    splits=examples(db)
    dest.mkdir(parents=True,exist_ok=False)
    meta=dict(stats,doi='10.24432/C5K306',license='CC BY 4.0',input_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),splits={})
    for name,rows in splits.items():
        blob=''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows).encode()
        (dest/(name+'.jsonl')).write_bytes(blob)
        meta['splits'][name]=dict(count=len(rows),sha256=hashlib.sha256(blob).hexdigest())
    (dest/'manifest.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    return meta


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--db',type=Path,default=DEFAULT)
    p.add_argument('--input',type=Path,default=SAMPLE)
    p.add_argument('--export',type=Path)
    a=p.parse_args()
    with closing(connect(a.db,True)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        stats=install(db,a.input)
        print(json.dumps(dict(dataset=export(db,a.export,a.input,stats) if a.export else stats,
                              by_contacts=summary(db)),indent=2))
