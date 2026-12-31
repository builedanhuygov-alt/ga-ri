import os
from sqlalchemy import create_engine, inspect

db_url = None
with open('.env.local') as f:
    for line in f:
        if line.startswith('DATABASE_URL='):
            db_url = line.split('=', 1)[1].strip().strip('"').strip("'")
            break

if not db_url:
    print("No DATABASE_URL found")
    exit(1)

engine = create_engine(db_url)
inspector = inspect(engine)
tables = inspector.get_table_names()
print("Tables in Neon:", tables)
for t in tables:
    cols = [f"{c['name']} ({c['type']})" for c in inspector.get_columns(t)]
    print(f"\nTable {t}:")
    print(", ".join(cols))
