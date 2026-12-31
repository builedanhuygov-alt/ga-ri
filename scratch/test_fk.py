import sqlite3

conn = sqlite3.connect(':memory:')
conn.execute('PRAGMA foreign_keys = ON;')
conn.execute('''
CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT);
''')
conn.execute('''
CREATE TABLE diagnoses (
    id INTEGER PRIMARY KEY,
    user_id INTEGER DEFAULT 1,
    FOREIGN KEY (user_id) REFERENCES users (id)
);
''')

try:
    conn.execute('INSERT INTO diagnoses (id) VALUES (1);')
except Exception as e:
    print('Failed as expected without user:', e)

conn.execute("INSERT INTO users (id, name) VALUES (1, 'Admin');")
conn.execute('INSERT INTO diagnoses (id) VALUES (1);')
print('Succeeded after user 1 inserted!')
