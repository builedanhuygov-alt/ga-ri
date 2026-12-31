import sqlite3

with sqlite3.connect("database/disease_detector.db") as conn:
    cur = conn.cursor()
    cur.execute("SELECT * FROM user_quotas WHERE client_identifier = 'test_key_abc';")
    print(cur.fetchall())
