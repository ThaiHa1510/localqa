"""Initialize the V1 demo once. Never reset an existing database."""
from db_v1 import DEFAULT as DB_PATH, initialize as create_database

if __name__ == '__main__':
    if DB_PATH.exists():
        print(f'Giữ nguyên {DB_PATH}')
    else:
        print(create_database())
