import sqlite3
import os
import sys
import hashlib
import json

sys.stdout.reconfigure(encoding='utf-8')

def mask_email(email: str) -> str:
    if not email:
        return "none"
    parts = email.split('@')
    if len(parts) != 2:
        return "invalid"
    name, domain = parts
    if len(name) <= 2:
        masked_name = name[0] + "*"
    else:
        masked_name = name[:2] + "***" + name[-1]
    return f"{masked_name}@{domain}"

def hash_val(val: str) -> str:
    if not val:
        return "none"
    return hashlib.sha256(val.strip().lower().encode('utf-8')).hexdigest()[:12]

# 1. Connect to SQLite read-only
sqlite_path = 'database/disease_detector.db'
conn_sqlite = sqlite3.connect(f"file:{os.path.abspath(sqlite_path)}?mode=ro", uri=True)
cur_sqlite = conn_sqlite.cursor()

# 2. Connect to Neon read-only
neon_url = None
if os.path.exists('.env.local'):
    with open('.env.local', 'r', encoding='utf-8') as f:
        for line in f:
            if line.startswith('DATABASE_URL='):
                neon_url = line.split('=', 1)[1].strip().strip('"').strip("'")
                break

neon_users = {}
if neon_url:
    try:
        import psycopg2
        with psycopg2.connect(neon_url) as conn_neon:
            with conn_neon.cursor() as cur_neon:
                cur_neon.execute("SELECT id, email, account_type, is_active, is_verified, created_at FROM users;")
                for u in cur_neon.fetchall():
                    # u: (id, email, account_type, is_active, is_verified, created_at)
                    email_norm = (u[1] or "").strip().lower()
                    neon_users[email_norm] = {
                        "neon_id": u[0],
                        "email_masked": mask_email(u[1]),
                        "email_hash": hash_val(u[1]),
                        "account_type": u[2],
                        "is_active": u[3],
                        "is_verified": u[4],
                        "created_at": str(u[5])
                    }
    except Exception as e:
        print(f"Neon connection error: {e}")

print(f"=== NEON USERS LOADED: {len(neon_users)} ===")

# 3. Analyze SQLite users
cur_sqlite.execute("SELECT id, email, account_type, is_active, firebase_uid, created_at FROM users;")
sqlite_users = cur_sqlite.fetchall()
print(f"=== SQLITE USERS LOADED: {len(sqlite_users)} ===")

matched_users = []
unmatched_users = []
conflicted_users = []

for u in sqlite_users:
    uid, email, acc_type, is_act, fb_uid, created_at = u
    email_norm = (email or "").strip().lower()
    
    if email_norm in neon_users:
        neon_u = neon_users[email_norm]
        match_info = {
            "sqlite_id": uid,
            "neon_id": neon_u["neon_id"],
            "email_masked": mask_email(email),
            "email_hash": hash_val(email),
            "sqlite_acc_type": acc_type,
            "neon_acc_type": neon_u["account_type"],
            "sqlite_created": created_at,
            "neon_created": neon_u["created_at"],
            "id_changed": (uid != neon_u["neon_id"])
        }
        if uid != neon_u["neon_id"]:
            # ID mismatch conflict!
            match_info["status"] = "CONFLICT_ID_DRIFT"
            conflicted_users.append(match_info)
        else:
            match_info["status"] = "MATCHED_EXACT_ID"
            matched_users.append(match_info)
    else:
        unmatched_users.append({
            "sqlite_id": uid,
            "email_masked": mask_email(email),
            "email_hash": hash_val(email),
            "sqlite_acc_type": acc_type,
            "status": "UNMATCHED_LEGACY"
        })

print(f"Exact Matches (Same ID & Email): {len(matched_users)}")
print(f"Conflicted Matches (Email matched, but ID changed): {len(conflicted_users)}")
print(f"Unmatched Legacy Users (Exists only in SQLite): {len(unmatched_users)}")

print("\n--- MATCHED & CONFLICT DETAILS ---")
for m in matched_users:
    print(f"MATCH: SQLite ID={m['sqlite_id']} <-> Neon ID={m['neon_id']} | Email={m['email_masked']} | SQL_Type={m['sqlite_acc_type']} vs Neon_Type={m['neon_acc_type']}")

for c in conflicted_users:
    print(f"CONFLICT: SQLite ID={c['sqlite_id']} <-> Neon ID={c['neon_id']} (DRIFT) | Email={c['email_masked']} | SQL_Type={c['sqlite_acc_type']} vs Neon_Type={c['neon_acc_type']}")

# 4. Check Subscriptions mapping
cur_sqlite.execute("SELECT id, user_id, plan_id, status, billing_interval, start_date, end_date FROM user_subscriptions;")
sqlite_subs = cur_sqlite.fetchall()
print(f"\n=== SQLITE SUBSCRIPTIONS LOADED: {len(sqlite_subs)} ===")

matched_user_ids_sqlite = {m["sqlite_id"]: m["neon_id"] for m in matched_users}
conflicted_user_ids_sqlite = {c["sqlite_id"]: c["neon_id"] for c in conflicted_users}
all_mapped_sqlite_ids = {**matched_user_ids_sqlite, **conflicted_user_ids_sqlite}

subs_matched_count = 0
subs_unmatched_count = 0
subs_status_breakdown = {}
subs_unverified_paid_pilot = 0

for s in sqlite_subs:
    sid, uid, plan_id, status, interval, sdate, edate = s
    key = f"{plan_id}:{status}"
    subs_status_breakdown[key] = subs_status_breakdown.get(key, 0) + 1
    
    if uid in all_mapped_sqlite_ids:
        subs_matched_count += 1
        neon_target_id = all_mapped_sqlite_ids[uid]
        print(f"MAPPED SUB: SubID={sid} | SQLite_UID={uid} -> Neon_UID={neon_target_id} | Plan={plan_id} | Status={status}")
    else:
        subs_unmatched_count += 1
        if plan_id not in ('free', 'guest') or status in ('pilot_active', 'active'):
            subs_unverified_paid_pilot += 1

print(f"\nSubscriptions linked to Mapped Users: {subs_matched_count}")
print(f"Subscriptions linked to Unmatched Legacy Users: {subs_unmatched_count}")
print(f"Unverified Paid / Pilot Entitlements on Unmatched Users: {subs_unverified_paid_pilot}")

# 5. Check Quotas mapping
cur_sqlite.execute("SELECT id, client_identifier, user_id, quota_limit, used_count FROM user_quotas;")
sqlite_quotas = cur_sqlite.fetchall()
quotas_mapped = 0
quotas_unmapped_user = 0
quotas_guest = 0
quotas_test = 0

for q in sqlite_quotas:
    qid, cid, uid, qlim, ucnt = q
    if cid.startswith('guest_'):
        quotas_guest += 1
    elif cid.startswith('user_'):
        if uid in all_mapped_sqlite_ids:
            quotas_mapped += 1
            print(f"MAPPED QUOTA: QuotaID={qid} | CID={cid} | SQLite_UID={uid} -> Neon_UID={all_mapped_sqlite_ids[uid]} | Limit={qlim} | Used={ucnt}")
        else:
            quotas_unmapped_user += 1
    else:
        quotas_test += 1

print(f"\nQuotas linked to Mapped Users: {quotas_mapped}")
print(f"Quotas linked to Unmatched Legacy Users: {quotas_unmapped_user}")
print(f"Quotas for Guests (IP): {quotas_guest}")
print(f"Quotas for Test Fixtures: {quotas_test}")

conn_sqlite.close()
