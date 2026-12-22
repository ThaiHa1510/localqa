"""Generate an isolated, reproducible, fictional workload for acceptance tests."""
from contextlib import closing
from datetime import date,timedelta
import argparse
from pathlib import Path
from db_v1 import initialize,connect


def generate(dest,customers=100000,payments=1000000):
    if not 1<=customers<=payments:
        raise ValueError('Cần ít nhất một thanh toán mỗi khách')
    initialize(dest,seed=False)
    dates=[(date(2023,1,1)+timedelta(days=n)).isoformat() for n in range(1461)]
    with closing(connect(dest,True)) as db,db:
        db.executemany('INSERT INTO customers VALUES(?,?,?,?)',
            ((f'C{i}',f'Mẫu {i}','Demo',dates[0]) for i in range(customers)))
        def leads():
            for i in range(customers):
                t=(i*73)%1400
                status=('won','qualified','new','lost','won')[i%5]
                yield (f'L{i}',f'C{i}',('Website','Referral','Event','Facebook')[i%4],
                       status,f'Sales{i%17}',dates[t],dates[t+1] if status!='new' else None,
                       dates[t+10] if status=='won' else None)
        db.executemany('INSERT INTO leads VALUES(?,?,?,?,?,?,?,?)',leads())
        db.executemany('INSERT INTO loss_dates VALUES(?,?)',
            ((f'L{i}',dates[(i*73)%1400+9]) for i in range(3,customers,5)))
        def invoices():
            for i in range(payments):
                t=(i*47)%1420
                yield (f'I{i}',f'C{i%customers}',dates[t],dates[t+30],100000+(i%91)*1000,1000,'issued')
        db.executemany('INSERT INTO invoices VALUES(?,?,?,?,?,?,?)',invoices())
        db.executemany('INSERT INTO payments VALUES(?,?,?,?)',
            ((f'P{i}',f'I{i}',dates[(i*47)%1420+i%40],(100+(i%91))*(550 if i%7==0 else 1100)) for i in range(payments)))
        db.executemany('INSERT INTO refunds VALUES(?,?,?,?)',
            ((f'R{i}',f'P{i}',dates[(i*47)%1420+40],5000) for i in range(0,payments,97)))
        db.executemany('INSERT INTO credit_notes VALUES(?,?,?,?)',
            ((f'N{i}',f'I{i}',dates[(i*47)%1420+40],10000) for i in range(0,payments,131)))
    return dest


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--dest',required=True,type=Path)
    p.add_argument('--customers',default=100000,type=int)
    p.add_argument('--payments',default=1000000,type=int)
    a=p.parse_args()
    print(generate(a.dest,a.customers,a.payments))
