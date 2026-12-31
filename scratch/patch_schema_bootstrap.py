import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
target = root / "gari_database.py"

content = target.read_text(encoding="utf-8")
c_norm = content.replace("\r\n", "\n")

search_str = """def init_database() -> None:
    \"\"\"Initialize necessary tables with proper schemas and indexes.\"\"\"
    with get_connection() as conn:
        cursor = conn.cursor()

        # 0. Users and Auth Tables"""

replace_str = """def init_database() -> None:
    \"\"\"Initialize necessary tables with proper schemas and indexes.\"\"\"
    with get_connection() as conn:
        cursor = conn.cursor()

        # Base schema bootstrap (ensures tables like chat_history, crops exist)
        _schema_sql_path = Path(__file__).resolve().parent / "database" / "schema.sql"
        if _schema_sql_path.exists():
            with open(_schema_sql_path, "r", encoding="utf-8") as _sf:
                cursor.executescript(_sf.read())

        # 0. Users and Auth Tables"""

if search_str not in c_norm:
    raise ValueError("search_str not found in gari_database.py")

new_c_norm = c_norm.replace(search_str, replace_str, 1)
ending = "\r\n" if "\r\n" in content else "\n"
if ending == "\r\n":
    new_c = new_c_norm.replace("\n", "\r\n")
else:
    new_c = new_c_norm

target.write_text(new_c, encoding="utf-8")
print("gari_database.py successfully patched with base schema bootstrap!")
