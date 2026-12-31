from pathlib import Path

target = Path("gari_b2b.py")
content = target.read_text(encoding="utf-8")
c_norm = content.replace("\r\n", "\n")

s = """                # Add User 1 as Owner
                cursor.execute(\"\"\"
                INSERT INTO organization_members (organization_id, user_id, role)
                VALUES (?, ?, 'owner')
                \"\"\", (org_id, 1))

                # Add User 7 (sample farmer) as Member
                cursor.execute(\"\"\"
                INSERT INTO organization_members (organization_id, user_id, role)
                VALUES (?, 7, 'member')
                \"\"\", (org_id,))"""

r = """                # Add User 1 as Owner
                cursor.execute(\"\"\"
                INSERT INTO organization_members (organization_id, user_id, role)
                VALUES (?, ?, 'owner')
                \"\"\", (org_id, 1))

                # Ensure User 7 exists before adding as Member (satisfies foreign key)
                cursor.execute(\"\"\"
                INSERT OR IGNORE INTO users (id, full_name, name, email, account_type)
                VALUES (7, 'Nông Dân Ba Vì 7', 'Farmer 7', 'farmer7@bavi.coop', 'farmer')
                \"\"\")

                # Add User 7 (sample farmer) as Member
                cursor.execute(\"\"\"
                INSERT INTO organization_members (organization_id, user_id, role)
                VALUES (?, 7, 'member')
                \"\"\", (org_id,))"""

if s not in c_norm:
    raise ValueError("Target block not found in gari_b2b.py")

new_c_norm = c_norm.replace(s, r, 1)
ending = "\r\n" if "\r\n" in content else "\n"
if ending == "\r\n":
    new_c = new_c_norm.replace("\n", "\r\n")
else:
    new_c = new_c_norm

target.write_text(new_c, encoding="utf-8")
print("gari_b2b.py successfully patched!")
