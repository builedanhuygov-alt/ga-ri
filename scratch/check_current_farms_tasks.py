import sys
sys.path.insert(0, '.')
import gari_database

with gari_database.get_connection() as conn:
    cursor = conn.cursor()
    cursor.execute("SELECT id, user_id, name, location, province, primary_crop, variety, area_hectare FROM farms;")
    farms = cursor.fetchall()
    print(f"Total farms in database: {len(farms)}")
    for f in farms[:10]:
        msg = f"  Farm #{f['id']}: '{f['name']}', user_id={f['user_id']}, crop={f['primary_crop']}, prov={f['province']}"
        print(msg.encode('ascii', errors='replace').decode('ascii'))
        
    cursor.execute("SELECT id, user_id, farm_id, title, due_date, status, task_type FROM cultivation_tasks LIMIT 10;")
    tasks = cursor.fetchall()
    print(f"\nSample cultivation tasks ({len(tasks)}):")
    for t in tasks:
        msg = f"  Task #{t['id']}: '{t['title']}', farm_id={t['farm_id']}, user={t['user_id']}, date={t['due_date']}, status={t['status']}"
        print(msg.encode('ascii', errors='replace').decode('ascii'))
