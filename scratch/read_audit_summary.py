import json

with open("scratch/e00_audit_summary.json", "r", encoding="utf-8") as f:
    data = json.load(f)

print("PHP Files Found:", len(data.get("php_files_found", [])))
print("Frontend Pages Count:", len(data.get("frontend_pages", [])))
print("Frontend Pages List:", data.get("frontend_pages", []))
print("Neon Status:", data.get("neon_status"))
print("Neon Tables:", list(data.get("neon_tables", {}).keys()))
print("SQLite Tables:", len(data.get("sqlite_tables", {})))
print("Models Count:", data.get("models_count"))
print("Configured Env Keys:", data.get("configured_env_var_names"))
