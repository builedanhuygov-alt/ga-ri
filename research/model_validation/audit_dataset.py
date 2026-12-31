#!/usr/bin/env python3
"""
GARI AI LAB — Dataset Forensic Audit Script (Phase 1)
Audits dataset directories, validates image integrity, computes cryptographic (SHA-256)
and perceptual (dHash) hashes, detects duplicates/data leakage, and evaluates class balance.
"""

import os
import sys
import argparse
import hashlib
import json
import csv
import time
from pathlib import Path
from collections import defaultdict, Counter
from typing import Dict, List, Tuple, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image
import numpy as np

# Botanical & Common Crop Taxonomy Mapping
BOTANICAL_TAXONOMY = {
    "tomato": {
        "crop_name": "Tomato",
        "crop_name_vi": "Cà chua",
        "scientific_name": "Solanum lycopersicum",
        "family": "Solanaceae",
        "has_specialist": True,
        "specialist_classes": 13,
        "specialist_arch": "convnext_small",
    },
    "bell_pepper": {
        "crop_name": "Bell Pepper",
        "crop_name_vi": "Ớt chuông",
        "scientific_name": "Capsicum annuum",
        "family": "Solanaceae",
        "has_specialist": False,
        "specialist_classes": 2, # Handled via Model tong masked logits
        "specialist_arch": "vit_base",
    },
    "potato": {
        "crop_name": "Potato",
        "crop_name_vi": "Khoai tây",
        "scientific_name": "Solanum tuberosum",
        "family": "Solanaceae",
        "has_specialist": False,
        "specialist_classes": 3,
        "specialist_arch": "convnext_small (or Model tong)",
    },
    "coffee": {
        "crop_name": "Coffee",
        "crop_name_vi": "Cà phê",
        "scientific_name": "Coffea canephora / arabica",
        "family": "Rubiaceae",
        "has_specialist": True,
        "specialist_classes": 7,
        "specialist_arch": "convnext_small",
    },
    "black_pepper": {
        "crop_name": "Black Pepper",
        "crop_name_vi": "Hồ tiêu",
        "scientific_name": "Piper nigrum",
        "family": "Piperaceae",
        "has_specialist": True,
        "specialist_classes": 3,
        "specialist_arch": "convnext_small",
    },
    "rice": {
        "crop_name": "Rice",
        "crop_name_vi": "Lúa",
        "scientific_name": "Oryza sativa",
        "family": "Poaceae",
        "has_specialist": True,
        "specialist_classes": 14,
        "specialist_arch": "convnext_small",
    },
    "maize": {
        "crop_name": "Maize",
        "crop_name_vi": "Ngô",
        "scientific_name": "Zea mays",
        "family": "Poaceae",
        "has_specialist": True,
        "specialist_classes": 11,
        "specialist_arch": "convnext_small",
    },
    "durian": {
        "crop_name": "Durian",
        "crop_name_vi": "Sầu riêng",
        "scientific_name": "Durio zibethinus",
        "family": "Malvaceae",
        "has_specialist": False,
        "specialist_classes": 0,
        "specialist_arch": None,
    },
    "chili": {
        "crop_name": "Chili",
        "crop_name_vi": "Ớt cay / ớt chỉ thiên",
        "scientific_name": "Capsicum frutescens / annuum",
        "family": "Solanaceae",
        "has_specialist": False,
        "specialist_classes": 0,
        "specialist_arch": None,
    }
}

VALID_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    """Computes difference hash (dHash) as a 64-bit hexadecimal string."""
    try:
        # Resize to (width = hash_size + 1, height = hash_size)
        resized = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
        pixels = np.array(resized, dtype=np.int16)
        # Compute horizontal gradient
        diff = pixels[:, 1:] > pixels[:, :-1]
        val = 0
        for b in diff.flatten():
            val = (val << 1) | int(b)
        return f"{val:016x}"
    except Exception:
        return "0000000000000000"


def hamming_distance(h1: str, h2: str) -> int:
    """Computes bit-level Hamming distance between two 16-char hex hashes."""
    try:
        val1 = int(h1, 16)
        val2 = int(h2, 16)
        return bin(val1 ^ val2).count("1")
    except Exception:
        return 64


def audit_single_file(file_path: Path, base_dir: Path) -> Dict[str, Any]:
    """Inspects a single image file for corruption, hashes, and metadata."""
    rel_path = file_path.relative_to(base_dir).as_posix()
    file_size = file_path.stat().st_size
    
    # 1. Byte-level checksum (SHA-256)
    try:
        data = file_path.read_bytes()
        sha256 = hashlib.sha256(data).hexdigest()
    except Exception as e:
        return {
            "rel_path": rel_path,
            "abs_path": str(file_path),
            "file_size": file_size,
            "sha256": None,
            "dhash": None,
            "is_corrupt": True,
            "error": f"Read error: {e}",
            "width": 0,
            "height": 0,
            "format": None
        }

    # 2. Image integrity verification
    try:
        with Image.open(file_path) as im:
            im.verify()
        
        # Re-open for actual reading & hashing (verify closes/invalidates the file pointer)
        with Image.open(file_path) as im:
            width, height = im.size
            im_format = im.format
            dhash = compute_dhash(im)
            
        return {
            "rel_path": rel_path,
            "abs_path": str(file_path),
            "file_size": file_size,
            "sha256": sha256,
            "dhash": dhash,
            "is_corrupt": False,
            "error": None,
            "width": width,
            "height": height,
            "format": im_format
        }
    except Exception as e:
        return {
            "rel_path": rel_path,
            "abs_path": str(file_path),
            "file_size": file_size,
            "sha256": sha256,
            "dhash": None,
            "is_corrupt": True,
            "error": f"Image corrupt: {e}",
            "width": 0,
            "height": 0,
            "format": None
        }


def parse_crop_and_class_from_path(rel_path: str) -> Tuple[str, str, str]:
    """Infers (crop_group, disease_class, dataset_source) from directory structure."""
    parts = Path(rel_path).parts
    source = parts[0] if parts else "unknown"
    
    # Example paths:
    # data/organized/PlantVillage/Tomato_Early_blight/xxx.JPG
    # data/organized/Tomato/Tomato_Early_blight/xxx.JPG
    # data/organized/Pepper/Bell_Healthy/xxx.JPG
    # test_fixtures_colab/tomato_early_blight.jpg
    # data/field_dataset/images/field_...jpg
    
    if len(parts) >= 4 and parts[0] == "data" and parts[1] == "organized":
        source = parts[2] # PlantVillage, Tomato, Pepper, Potato
        disease_folder = parts[3]
        if "Tomato" in disease_folder or source == "Tomato":
            crop = "tomato"
            cls = disease_folder.replace("Tomato_", "").replace("Tomato__", "")
        elif "Pepper" in disease_folder or "Bell" in disease_folder or source == "Pepper":
            crop = "bell_pepper"
            cls = disease_folder.replace("Pepper__bell___", "").replace("Bell_", "")
        elif "Potato" in disease_folder or source == "Potato":
            crop = "potato"
            cls = disease_folder.replace("Potato___", "").replace("Potato_", "")
        else:
            crop = "unknown"
            cls = disease_folder
        return crop, cls, f"PlantVillage_{source}"

    if "test_fixtures_colab" in parts:
        fname = parts[-1].lower()
        if "tomato" in fname:
            return "tomato", fname.replace(".jpg", ""), "Colab_Fixture"
        elif "bell_pepper" in fname:
            return "bell_pepper", fname.replace(".jpg", ""), "Colab_Fixture"
        elif "pepper" in fname:
            # Ambiguous pepper fixture
            return "bell_pepper", fname.replace(".jpg", ""), "Colab_Fixture_Ambiguous"
        elif "potato" in fname:
            return "potato", fname.replace(".jpg", ""), "Colab_Fixture"
        elif "non_leaf" in fname or "blurry" in fname or "corrupted" in fname:
            return "non_leaf_or_corrupt", fname.replace(".jpg", ""), "Colab_Fixture_Adversarial"
        return "fixture", fname.replace(".jpg", ""), "Colab_Fixture"

    if "field_dataset" in parts:
        return "coffee", "Hemileia_vastatrix_Rust", "Vietnam_Field_Collection_DakLak"

    if "test_samples_17" in parts:
        return "adversarial_quality", parts[-1], "Gari_Test_Samples_17"

    return "miscellaneous", parts[-1], "Local_Misc"


def run_dataset_audit(
    workspace_root: Path,
    target_dirs: List[Path],
    max_workers: int = 8
) -> Dict[str, Any]:
    """Runs parallel inspection of all target image directories."""
    print("=" * 80)
    print("GARI AI LAB — PHASE 1 DATASET FORENSIC AUDIT")
    print(f"Workspace root: {workspace_root.resolve()}")
    print("=" * 80)

    # 1. Enumerate files
    all_files: List[Tuple[Path, Path]] = []
    for t_dir in target_dirs:
        abs_t = (workspace_root / t_dir).resolve()
        if not abs_t.exists():
            print(f"[SKIP] Target directory not found: {abs_t}")
            continue
        print(f"[SCAN] Scanning directory: {abs_t}...")
        for root, _, files in os.walk(abs_t):
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext in VALID_IMAGE_EXTS:
                    full_p = Path(root) / f
                    all_files.append((full_p, workspace_root))

    print(f"\nDiscovered {len(all_files):,} candidate images across target directories.")
    t0 = time.time()

    # 2. Parallel Processing
    records: List[Dict[str, Any]] = []
    print(f"Executing SHA-256 and dHash computation using {max_workers} threads...")
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(audit_single_file, fp, base): fp for fp, base in all_files}
        completed = 0
        total = len(futures)
        for fut in as_completed(futures):
            res = fut.result()
            records.append(res)
            completed += 1
            if completed % 5000 == 0 or completed == total:
                elapsed = time.time() - t0
                rate = completed / max(elapsed, 0.001)
                print(f"   Processed {completed:,}/{total:,} images ({rate:.1f} img/s)...")

    duration = time.time() - t0
    print(f"\nAudit completed in {duration:.2f} seconds ({len(records)/max(duration, 0.001):.1f} img/s).")

    # 3. Aggregations & Duplicate Detection
    sha_map: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    dhash_map: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    corrupt_records: List[Dict[str, Any]] = []
    crop_counts: Counter = Counter()
    crop_class_counts: Dict[str, Counter] = defaultdict(Counter)
    source_counts: Counter = Counter()

    for r in records:
        crop, cls, src = parse_crop_and_class_from_path(r["rel_path"])
        r["inferred_crop"] = crop
        r["inferred_class"] = cls
        r["source"] = src
        
        crop_counts[crop] += 1
        crop_class_counts[crop][cls] += 1
        source_counts[src] += 1

        if r["is_corrupt"]:
            corrupt_records.append(r)
        else:
            if r["sha256"]:
                sha_map[r["sha256"]].append(r)
            if r["dhash"]:
                dhash_map[r["dhash"]].append(r)

    # Identical SHA-256 collisions
    exact_duplicates = {sha: lst for sha, lst in sha_map.items() if len(lst) > 1}
    total_duplicated_files = sum(len(lst) - 1 for lst in exact_duplicates.values())
    unique_sha_count = len(sha_map)

    # Perceptual hash collision analysis
    perceptual_duplicates = {dh: lst for dh, lst in dhash_map.items() if len(lst) > 1}

    # Check cross-directory duplication between Tomato / Pepper / Potato and PlantVillage
    triplication_stats = {
        "plantvillage_total": source_counts.get("PlantVillage_PlantVillage", 0),
        "tomato_folder_total": source_counts.get("PlantVillage_Tomato", 0),
        "pepper_folder_total": source_counts.get("PlantVillage_Pepper", 0),
        "potato_folder_total": source_counts.get("PlantVillage_Potato", 0),
    }

    # Species representation assessment
    species_status = {}
    for crop_key, b_info in BOTANICAL_TAXONOMY.items():
        count = crop_counts.get(crop_key, 0)
        classes_present = len(crop_class_counts.get(crop_key, {}))
        
        if count == 0:
            status = "BLOCKED_NO_DATA"
        elif count < 100:
            status = "INSUFFICIENT_VALIDATION_DATA"
        else:
            status = "AVAILABLE_LAB_ONLY" if "PlantVillage" in str(list(crop_class_counts.get(crop_key, {}).keys())) or crop_key in ("tomato", "bell_pepper", "potato") else "AVAILABLE"
            
        species_status[crop_key] = {
            "crop_name": b_info["crop_name"],
            "crop_name_vi": b_info["crop_name_vi"],
            "scientific_name": b_info["scientific_name"],
            "total_images": count,
            "classes_detected": classes_present,
            "expected_specialist_classes": b_info["specialist_classes"],
            "status": status,
            "classes": dict(crop_class_counts.get(crop_key, {}))
        }

    return {
        "summary": {
            "total_files_audited": len(records),
            "unique_sha256_images": unique_sha_count,
            "corrupt_files_count": len(corrupt_records),
            "exact_duplicate_groups": len(exact_duplicates),
            "excess_duplicate_copies": total_duplicated_files,
            "perceptual_dhash_groups": len(perceptual_duplicates),
            "execution_seconds": round(duration, 2),
            "triplication_breakdown": triplication_stats
        },
        "species_status": species_status,
        "corrupt_records": corrupt_records,
        "exact_duplicates_sample": [
            {"sha256": k, "count": len(v), "paths": [item["rel_path"] for item in v[:4]]}
            for k, v in list(exact_duplicates.items())[:10]
        ],
        "records": records
    }


def write_manifest_csv(records: List[Dict[str, Any]], output_path: Path):
    """Writes the standardized dataset manifest CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "image_id",
        "relative_path",
        "crop_species",
        "disease_label",
        "source",
        "file_size_bytes",
        "width",
        "height",
        "format",
        "sha256_hash",
        "dhash",
        "is_corrupt",
        "error_message"
    ]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for idx, r in enumerate(records, 1):
            writer.writerow({
                "image_id": f"IMG_{idx:06d}",
                "relative_path": r["rel_path"],
                "crop_species": r["inferred_crop"],
                "disease_label": r["inferred_class"],
                "source": r["source"],
                "file_size_bytes": r["file_size"],
                "width": r["width"],
                "height": r["height"],
                "format": r["format"],
                "sha256_hash": r["sha256"],
                "dhash": r["dhash"],
                "is_corrupt": r["is_corrupt"],
                "error_message": r["error"] or ""
            })
    print(f"[SAVED] Manifest CSV written: {output_path} ({len(records):,} rows)")


def main():
    parser = argparse.ArgumentParser(description="Gari Dataset Forensic Audit")
    parser.add_argument("--workspace", type=str, default=".", help="Root workspace directory")
    parser.add_argument("--output-csv", type=str, default="research/GARI_DATASET_MANIFEST.csv", help="Path for manifest CSV")
    parser.add_argument("--output-json", type=str, default="research/model_validation/dataset_audit_results.json", help="Path for summary JSON")
    parser.add_argument("--threads", type=int, default=8, help="Worker threads")
    args = parser.parse_args()

    workspace_p = Path(args.workspace).resolve()
    target_dirs = [
        Path("data/organized"),
        Path("test_fixtures_colab"),
        Path("data/field_dataset"),
        Path("data/test_samples_17")
    ]

    results = run_dataset_audit(workspace_p, target_dirs, max_workers=args.threads)

    # Save CSV
    manifest_p = workspace_p / args.output_csv
    write_manifest_csv(results["records"], manifest_p)

    # Save JSON summary (omit full records array for compact size)
    summary_data = {k: v for k, v in results.items() if k != "records"}
    json_p = workspace_p / args.output_json
    json_p.parent.mkdir(parents=True, exist_ok=True)
    with open(json_p, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2, ensure_ascii=False)
    print(f"[SAVED] Audit Summary JSON written: {json_p}")

    # Print quick terminal report
    s = results["summary"]
    print("\n" + "=" * 80)
    print("PHASE 1 FORENSIC AUDIT SUMMARY")
    print("=" * 80)
    print(f"Total files audited:           {s['total_files_audited']:,}")
    print(f"Unique SHA-256 images:         {s['unique_sha256_images']:,}")
    print(f"Excess duplicate copies:       {s['excess_duplicate_copies']:,}")
    print(f"Corrupt/Unreadable files:      {s['corrupt_files_count']:,}")
    print("-" * 80)
    print("SPECIES VALIDATION STATUS:")
    for crop_key, sp in results["species_status"].items():
        print(f"  {sp['crop_name']:15s} ({sp['scientific_name']:28s}): {sp['total_images']:6,d} imgs | Status: {sp['status']}")
    print("=" * 80)


if __name__ == "__main__":
    main()
