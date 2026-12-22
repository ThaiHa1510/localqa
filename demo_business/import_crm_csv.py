"""Import reviewed CRM leads from CSV in one SQLite transaction."""
import csv, sys
from contextlib import closing
from controls import validate_lead
from db_v1 import connect
from pathlib import Path

REQUIRED = {'lead_id', 'customer_id', 'source', 'status', 'owner', 'created_at', 'qualified_at', 'won_at'}

def import_leads(database, csv_path):
    with open(csv_path, encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        if not rows or len(reader.fieldnames)!=len(REQUIRED) or set(reader.fieldnames)!=REQUIRED:
            raise ValueError(f'CSV phải có đúng cột: {sorted(REQUIRED)}')
    for row in rows:
        if None in row or None in row.values():
            raise ValueError('Dòng CSV thiếu hoặc thừa cột')
        for key in ('won_at','qualified_at'):
            row[key]=row[key] or None
        validate_lead(row)
    with closing(connect(database,True)) as connection, connection:
        connection.executemany('''INSERT INTO leads
            (lead_id, customer_id, source, status, owner, created_at, qualified_at, won_at)
            VALUES (:lead_id,:customer_id,:source,:status,:owner,:created_at,
                    NULLIF(:qualified_at, ''),NULLIF(:won_at, ''))''', rows)
    return len(rows)

if __name__ == '__main__':
    print(f'Đã import {import_leads(Path(sys.argv[1]), Path(sys.argv[2]))} leads')
