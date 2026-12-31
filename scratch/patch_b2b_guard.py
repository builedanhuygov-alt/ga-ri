with open("gari_b2b.py", "rb") as f:
    content = f.read()

target_crlf = b"            # Seed default demo organization for User 1 if not exists\r\n            cursor.execute(\"SELECT COUNT(*) FROM organizations\")\r\n            if cursor.fetchone()[0] == 0:"
target_lf = b"            # Seed default demo organization for User 1 if not exists\n            cursor.execute(\"SELECT COUNT(*) FROM organizations\")\n            if cursor.fetchone()[0] == 0:"

replacement_crlf = b"            # Seed default demo organization for User 1 ONLY in explicitly permitted environments\r\n            if is_b2b_demo_seed_allowed() and _should_seed_demo_b2b(cursor):"
replacement_lf = b"            # Seed default demo organization for User 1 ONLY in explicitly permitted environments\n            if is_b2b_demo_seed_allowed() and _should_seed_demo_b2b(cursor):"

if target_crlf in content:
    print("Found CRLF target, replacing...")
    new_content = content.replace(target_crlf, replacement_crlf, 1)
    with open("gari_b2b.py", "wb") as f:
        f.write(new_content)
    print("Replaced CRLF successfully.")
elif target_lf in content:
    print("Found LF target, replacing...")
    new_content = content.replace(target_lf, replacement_lf, 1)
    with open("gari_b2b.py", "wb") as f:
        f.write(new_content)
    print("Replaced LF successfully.")
else:
    print("TARGET NOT FOUND!")
    # Let's find where SELECT COUNT(*) FROM organizations is
    idx = content.find(b"SELECT COUNT(*) FROM organizations")
    print("Index of query:", idx)
    if idx != -1:
        print("Surrounding bytes:", repr(content[idx-100:idx+150]))
