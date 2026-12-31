import sys
sys.path.insert(0, ".")
import os
import csv
import json
import hashlib
import numpy as np
from pathlib import Path

csv_path = Path("GARI_PARITY_RAW_FLOAT32.csv")
npy_dir = Path("GARI_RAW_NPY")

with open(csv_path, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    rows = list(reader)

npy_checks = []
all_npy_matched = True

for r in rows:
    npy_file = r["binary_npy_file"]
    npy_path = npy_dir / npy_file
    if not npy_path.exists():
        npy_checks.append({
            "file": npy_file,
            "status": "MISSING"
        })
        all_npy_matched = False
        continue
        
    loaded_logits = np.load(npy_path)
    csv_logits = np.array([float(x) for x in r["raw_logits_float32_str"].split(";") if x.strip()], dtype=np.float32)
    
    diff = np.abs(loaded_logits - csv_logits)
    max_diff = float(np.max(diff))
    
    matched = (max_diff == 0.0)
    if not matched:
        all_npy_matched = False
        
    npy_checks.append({
        "file": npy_file,
        "crop_id": r["crop_id"],
        "fixture_name": r["fixture_name"],
        "max_diff": max_diff,
        "matched": matched
    })

# Check fixture hashes
fixtures_to_check = [
    {
        "path": "tests/fixtures/test_leaf.jpg",
        "expected_sha256": "139a8f22b737c029d06ada773a03359f9976831feb7fd66e9e39b59f41f331f7"
    },
    {
        "path": "test_leaf.jpg",
        "expected_sha256": "3320c46706d434c028aa93fde868140c48604a328844f2b1c553d020bdc9db06"
    }
]

fixture_results = []
for fix in fixtures_to_check:
    p = Path(fix["path"])
    h = hashlib.sha256()
    with open(p, "rb") as f:
        h.update(f.read())
    actual_hash = h.hexdigest()
    matched = (actual_hash.lower() == fix["expected_sha256"].lower())
    fixture_results.append({
        "path": fix["path"],
        "expected_sha256": fix["expected_sha256"],
        "actual_sha256": actual_hash,
        "matched": matched
    })

# Load pre/post parity execution results
parity_json_path = Path("scratch/true_prepost_parity_results.json")
with open(parity_json_path, "r", encoding="utf-8") as f:
    parity_results = json.load(f)

parity_summary = {
    "total_runs": len(parity_results),
    "max_delta_logit_across_all": max(item["max_delta_logit"] for item in parity_results),
    "max_delta_prob_across_all": max(item["max_delta_prob"] for item in parity_results),
    "top1_agreement_count": sum(1 for item in parity_results if item["top1_match"]),
    "top5_agreement_count": sum(1 for item in parity_results if item["top5_match"]),
    "exact_bit_parity_count": sum(1 for item in parity_results if item["exact_bit_parity"])
}

out_data = {
    "all_npy_matched_csv": all_npy_matched,
    "fixture_verifications": fixture_results,
    "pre_post_parity_summary": parity_summary,
    "npy_checks": npy_checks
}

out_path = Path("GARI_FINAL_ACCEPTANCE_AUDIT/evidence/parity_verification_results.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out_data, f, indent=2)

print(f"Parity verification complete. NPY Matched: {all_npy_matched}. Max Delta Logit: {parity_summary['max_delta_logit_across_all']}. Saved to {out_path}")
