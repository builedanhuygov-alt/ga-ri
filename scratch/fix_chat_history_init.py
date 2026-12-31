from pathlib import Path

target = Path("gari_database.py")
content = target.read_text(encoding="utf-8")
c_norm = content.replace("\r\n", "\n")

# 1. Remove the executescript block from lines 77-82
s1 = """        # Base schema bootstrap (ensures tables like chat_history, crops exist)
        _schema_sql_path = Path(__file__).resolve().parent / "database" / "schema.sql"
        if _schema_sql_path.exists():
            with open(_schema_sql_path, "r", encoding="utf-8") as _sf:
                cursor.executescript(_sf.read())

        # 0. Users and Auth Tables"""

r1 = """        # 0. Users and Auth Tables"""

if s1 in c_norm:
    c_norm = c_norm.replace(s1, r1, 1)
    print("Reverted executescript block.")
else:
    print("Warning: s1 not found.")

# 2. Add CREATE TABLE IF NOT EXISTS chat_history before migrating chat_history
s2 = """        # Migrate chat_history columns if missing"""

r2 = """        # Ensure chat_history table exists
        cursor.execute(\"\"\"
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            prediction_id INTEGER,
            user_message TEXT NOT NULL,
            bot_response TEXT NOT NULL,
            message_type TEXT DEFAULT 'disease_consultation',
            response_source TEXT DEFAULT 'openai',
            response_time_ms REAL,
            tokens_used INTEGER,
            actions_json TEXT,
            diagnosis_id INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        );
        \"\"\")

        # Migrate chat_history columns if missing"""

if s2 in c_norm:
    c_norm = c_norm.replace(s2, r2, 1)
    print("Added chat_history creation block.")
else:
    print("Warning: s2 not found.")

ending = "\r\n" if "\r\n" in content else "\n"
if ending == "\r\n":
    new_c = c_norm.replace("\n", "\r\n")
else:
    new_c = c_norm

target.write_text(new_c, encoding="utf-8")
print("gari_database.py successfully updated!")
