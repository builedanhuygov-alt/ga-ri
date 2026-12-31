import sqlite3
import json
from pathlib import Path

DB_PATH = Path("database/disease_detector.db")

def analyze():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT count(*) FROM diagnoses")
    total = cur.fetchone()[0]
    print(f"Total records in diagnoses table: {total}")

    cur.execute("SELECT diagnosis_status, count(*) as count FROM diagnoses GROUP BY diagnosis_status")
    print("\nBreakdown by diagnosis_status:")
    for r in cur.fetchall():
        print(f"  {r['diagnosis_status']}: {r['count']}")

    cur.execute("""
        SELECT id, crop_id, crop_name, predicted_disease, disease_name_vi,
               confidence, confidence_percent, severity, diagnosis_status,
               is_verified_by_expert, treatment_status, user_notes, created_at,
               regions_json, top_predictions_json
        FROM diagnoses
        WHERE diagnosis_status != 'diagnosed' OR diagnosis_status IS NULL
        ORDER BY id ASC
    """)
    rows = [dict(r) for r in cur.fetchall()]
    print(f"\nTotal non-diagnosed rows retrieved: {len(rows)}")

    by_status = {}
    for r in rows:
        st = r['diagnosis_status']
        by_status.setdefault(st, []).append(r)

    detailed_summary = {}

    for st, items in by_status.items():
        print(f"\n=======================================================")
        print(f">> Status Category: '{st}' ({len(items)} records)")
        print(f"=======================================================")
        
        crops = {}
        diseases = {}
        conf_dist = {"<50%": 0, "50-70%": 0, "70-90%": 0, ">=90%": 0}
        
        for r in items:
            c = r['crop_name'] or r['crop_id'] or 'Unknown'
            d = r['predicted_disease'] or 'None'
            crops[c] = crops.get(c, 0) + 1
            diseases[d] = diseases.get(d, 0) + 1
            
            conf = r.get('confidence_percent')
            if conf is None and r.get('confidence') is not None:
                conf = r['confidence'] * 100
            if conf is None:
                conf = 0.0
            
            if conf < 50:
                conf_dist["<50%"] += 1
            elif conf < 70:
                conf_dist["50-70%"] += 1
            elif conf < 90:
                conf_dist["70-90%"] += 1
            else:
                conf_dist[">=90%"] += 1

        print("  Crops distribution:", json.dumps(crops, ensure_ascii=False))
        print("  Disease/Label distribution:", json.dumps(diseases, ensure_ascii=False))
        print("  Confidence distribution:", conf_dist)
        print("\n  Sample individual records (first 5):")
        for r in items[:5]:
            print(f"    - ID #{r['id']}: crop='{r['crop_id']}', pred='{r['predicted_disease']}', conf={r['confidence_percent']}%, date='{r['created_at']}', notes='{r['user_notes']}'")

        detailed_summary[st] = {
            "count": len(items),
            "crops": crops,
            "diseases": diseases,
            "confidence_distribution": conf_dist,
            "sample_ids": [r['id'] for r in items[:10]]
        }

    # Save complete JSON analysis
    out_file = Path("scratch/unsuccessful_diagnoses_analysis.json")
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump({
            "total_records": total,
            "unsuccessful_total": len(rows),
            "categories": detailed_summary,
            "records": rows
        }, f, indent=2, ensure_ascii=False)
    print(f"\n[+] Full breakdown written to {out_file}")

if __name__ == "__main__":
    analyze()
