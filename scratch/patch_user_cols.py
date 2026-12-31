from pathlib import Path

target = Path("gari_database.py")
content = target.read_text(encoding="utf-8")
c_norm = content.replace("\r\n", "\n")

s = """        # Migrate user columns if missing
        user_cols = [r[1] for r in cursor.execute("PRAGMA table_info(users)").fetchall()]
        for col, col_type in [
            ("is_admin", "BOOLEAN DEFAULT 0"),"""

r = """        # Migrate user columns if missing
        user_cols = [r[1] for r in cursor.execute("PRAGMA table_info(users)").fetchall()]
        for col, col_type in [
            ("full_name", "TEXT"),
            ("password_hash", "TEXT"),
            ("account_type", "TEXT DEFAULT 'farmer'"),
            ("location", "TEXT"),
            ("is_admin", "BOOLEAN DEFAULT 0"),"""

if s not in c_norm:
    raise ValueError("Target block not found in gari_database.py")

new_c_norm = c_norm.replace(s, r, 1)
ending = "\r\n" if "\r\n" in content else "\n"
if ending == "\r\n":
    new_c = new_c_norm.replace("\n", "\r\n")
else:
    new_c = new_c_norm

target.write_text(new_c, encoding="utf-8")
print("gari_database.py user_cols migration successfully patched!")
