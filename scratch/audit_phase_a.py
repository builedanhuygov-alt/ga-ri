import sqlite3
import psycopg2
import os
import json
import psutil
import shutil
from pathlib import Path
from datetime import datetime, timezone

def get_db_url():
    db_url = os.environ.get("DATABASE_URL")
    if not db_url and Path(".env.local").exists():
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("DATABASE_URL="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return db_url

def main():
    report = {}

    # 1. SQLite audit
    p = Path("database/disease_detector.db")
    if p.exists():
        conn = sqlite3.connect(str(p))
        c = conn.cursor()
        c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = [r[0] for r in c.fetchall()]
        table_counts = {}
        for t in tables:
            try:
                c.execute(f'SELECT count(*) FROM "{t}"')
                table_counts[t] = c.fetchone()[0]
            except Exception as e:
                table_counts[t] = str(e)
        report["sqlite"] = {
            "path": str(p.resolve()),
            "file_size_mb": round(p.stat().st_size / (1024 * 1024), 2),
            "table_count": len(tables),
            "top_tables": {k: table_counts[k] for k in sorted(table_counts, key=table_counts.get, reverse=True)[:25]}
        }

    # 2. Storage audit
    storage_dirs = ["uploads", "static", "models"]
    storage_stats = {}
    for d in storage_dirs:
        dp = Path(d)
        if dp.exists():
            files = list(dp.rglob("*"))
            total_size = sum(f.stat().st_size for f in files if f.is_file())
            storage_stats[d] = {
                "file_count": len([f for f in files if f.is_file()]),
                "total_size_mb": round(total_size / (1024 * 1024), 2)
            }
        else:
            storage_stats[d] = "NOT_FOUND"
    report["storage"] = storage_stats

    # 3. Model Inventory
    models_dir = Path("models")
    model_files = []
    if models_dir.exists():
        for mf in models_dir.rglob("*"):
            if mf.suffix.lower() in [".safetensors", ".pth", ".pt", ".onnx"]:
                model_files.append({
                    "name": mf.name,
                    "parent": mf.parent.name,
                    "size_mb": round(mf.stat().st_size / (1024 * 1024), 2),
                    "ext": mf.suffix.lower()
                })
    report["models"] = {
        "total_checkpoints": len(model_files),
        "total_size_mb": round(sum(m["size_mb"] for m in model_files), 2),
        "crops_covered": list(set(m["parent"] for m in model_files))
    }

    # 4. Hardware resources
    vm = psutil.virtual_memory()
    du = shutil.disk_usage(".")
    report["hardware"] = {
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "cpu_count": psutil.cpu_count(),
        "ram_total_gb": round(vm.total / (1024 ** 3), 2),
        "ram_used_gb": round(vm.used / (1024 ** 3), 2),
        "ram_percent": vm.percent,
        "disk_total_gb": round(du.total / (1024 ** 3), 2),
        "disk_free_gb": round(du.free / (1024 ** 3), 2)
    }

    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
