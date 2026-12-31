from pathlib import Path

target = Path("gari_database.py")
content = target.read_text(encoding="utf-8")
c_norm = content.replace("\r\n", "\n")

search_str = """def _seed_initial_data() -> None:
    \"\"\"Seed initial realistic Vietnamese farms and risk alerts if tables are empty.\"\"\"
    with get_connection() as conn:
        cursor = conn.cursor()

        # Seed farms if count == 0"""

replace_str = """def _seed_initial_data() -> None:
    \"\"\"Seed initial realistic Vietnamese farms and risk alerts if tables are empty.\"\"\"
    with get_connection() as conn:
        cursor = conn.cursor()

        # Seed system user if empty to satisfy foreign key constraints
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            cursor.execute(\"\"\"
            INSERT OR IGNORE INTO users (id, full_name, name, email, account_type)
            VALUES (1, 'GARI System User', 'GARI System', 'system@gari.internal', 'farmer')
            \"\"\")

        # Seed farms if count == 0"""

if search_str not in c_norm:
    raise ValueError("search_str not found in gari_database.py")

new_c_norm = c_norm.replace(search_str, replace_str, 1)
ending = "\r\n" if "\r\n" in content else "\n"
if ending == "\r\n":
    new_c = new_c_norm.replace("\n", "\r\n")
else:
    new_c = new_c_norm

target.write_text(new_c, encoding="utf-8")
print("gari_database.py successfully patched with user seeding safeguard!")
