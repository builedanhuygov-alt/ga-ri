import sqlite3, time, sys
conn = sqlite3.connect(r'D:\leaf-diseases-detector-main\database\disease_detector_phase4_audit.db', timeout=10.0)
conn.execute("INSERT INTO diagnoses (user_id, crop_id, crop_name, predicted_disease, confidence) VALUES (99999, 'Tomato', 'Cà chua', 'Killed Process Probe', 0.5)")
conn.execute("UPDATE user_quotas SET used_count = used_count + 1 WHERE client_identifier = 'user_killed_proc'")
print("TRANSACTION_OPEN", flush=True)
time.sleep(10)
