from pathlib import Path

target = Path("gari_b2b.py")
content = target.read_text(encoding="utf-8")
c_norm = content.replace("\r\n", "\n")

s = """            # Seed default demo organization for User 1 if not exists
            cursor.execute("SELECT COUNT(*) FROM organizations")
            if cursor.fetchone()[0] == 0:
                # Seed User 1's Coop"""

r = """            # Seed default demo organization for User 1 if not exists
            cursor.execute("SELECT COUNT(*) FROM organizations")
            if cursor.fetchone()[0] == 0:
                # Ensure User 1 exists before seeding demo organization
                cursor.execute(\"\"\"
                INSERT OR IGNORE INTO users (id, full_name, name, email, account_type)
                VALUES (1, 'GARI System Admin', 'Admin', 'admin@gari.vn', 'admin')
                \"\"\")
                # Seed User 1's Coop"""

if s not in c_norm:
    raise ValueError("Target block not found in gari_b2b.py")

new_c_norm = c_norm.replace(s, r, 1)
ending = "\r\n" if "\r\n" in content else "\n"
if ending == "\r\n":
    new_c = new_c_norm.replace("\n", "\r\n")
else:
    new_c = new_c_norm

target.write_text(new_c, encoding="utf-8")
print("gari_b2b.py User 1 safeguard successfully patched!")
