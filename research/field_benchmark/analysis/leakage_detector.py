"""
GARI Field Benchmark — Data Leakage & Partition Integrity Detector.
Enforces strict independence between Development, Validation, and Blind Test splits.
Provides exact SHA-256 duplicate auditing, partition cross-over checks, and reviewable perceptual duplicate screening.
"""

from typing import List, Dict, Set, Any, Tuple, Optional
from collections import defaultdict
import os
from PIL import Image


def compute_dhash(image_path: str, hash_size: int = 8) -> Optional[int]:
    """
    Computes 64-bit difference hash (dHash) for perceptual similarity comparison.
    Resizes image to (hash_size + 1, hash_size) grayscale and compares adjacent pixels.
    """
    if not image_path or not os.path.exists(image_path):
        return None
    try:
        with Image.open(image_path) as img:
            img = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
            pixels = list(img.getdata())
            
        diff = []
        for row in range(hash_size):
            for col in range(hash_size):
                pixel_left = pixels[row * (hash_size + 1) + col]
                pixel_right = pixels[row * (hash_size + 1) + col + 1]
                diff.append(pixel_left > pixel_right)

        decimal_value = 0
        for index, value in enumerate(diff):
            if value:
                decimal_value += 1 << index
        return decimal_value
    except Exception:
        return None


def hamming_distance(hash1: int, hash2: int) -> int:
    """Computes Hamming distance between two integer perceptual hashes."""
    x = hash1 ^ hash2
    return bin(x).count("1")


class DataLeakageDetector:
    """Audits dataset splits for specimen, session, location, and duplicate image leakage."""

    def __init__(self, records: List[Dict[str, Any]]):
        self.records = records

    def audit(self) -> Dict[str, Any]:
        """Runs complete structural and exact-match leakage audit across records."""
        if not self.records:
            return {
                "total_records": 0,
                "has_duplicate_images": False,
                "has_critical_leakage": False,
                "leakage_status": "EMPTY_DATASET",
                "missing_metadata": {
                    "missing_image_ids": 0,
                    "missing_hashes": 0,
                    "missing_sessions": 0,
                    "missing_locations": 0
                },
                "duplicate_image_ids": [],
                "duplicate_hashes": [],
                "leaked_images_across_splits": {},
                "leaked_hashes_across_splits": {},
                "leaked_specimens_across_splits": {},
                "leaked_sessions_across_splits": {},
                "leaked_locations_across_splits": {}
            }

        image_ids_by_split: Dict[str, Set[str]] = defaultdict(set)
        hashes_by_split: Dict[str, Set[str]] = defaultdict(set)
        specimens_by_split: Dict[str, Set[str]] = defaultdict(set)
        sessions_by_split: Dict[str, Set[str]] = defaultdict(set)
        locations_by_split: Dict[str, Set[str]] = defaultdict(set)
        
        all_image_ids: List[str] = []
        all_hashes: List[str] = []

        missing_img_ids = 0
        missing_hashes = 0
        missing_sessions = 0
        missing_locations = 0

        for r in self.records:
            split = r.get("split", "Blind_Test")
            img_id = str(r.get("image_id", "")).strip()
            sha = str(r.get("sha256_hash", "")).strip()
            specimen = str(r.get("specimen_id", "")).strip()
            session = str(r.get("collection_session_id", "")).strip()
            location = str(r.get("collection_location_id", "")).strip()

            if img_id:
                all_image_ids.append(img_id)
                image_ids_by_split[split].add(img_id)
            else:
                missing_img_ids += 1

            if sha:
                all_hashes.append(sha)
                hashes_by_split[split].add(sha)
            else:
                missing_hashes += 1

            if specimen:
                specimens_by_split[split].add(specimen)

            if session:
                sessions_by_split[split].add(session)
            else:
                missing_sessions += 1

            if location:
                locations_by_split[split].add(location)
            else:
                missing_locations += 1

        # 1. Exact Duplicate Image IDs
        duplicate_image_ids = [x for x in set(all_image_ids) if all_image_ids.count(x) > 1]

        # 2. Duplicate SHA256 hashes
        duplicate_hashes = [x for x in set(all_hashes) if all_hashes.count(x) > 1]

        # 3. Split Cross-Over Checks (Leakage)
        split_pairs = [("Development", "Blind_Test"), ("Validation", "Blind_Test"), ("Development", "Validation")]
        
        leaked_images: Dict[str, List[str]] = {}
        leaked_hashes: Dict[str, List[str]] = {}
        leaked_specimens: Dict[str, List[str]] = {}
        leaked_sessions: Dict[str, List[str]] = {}
        leaked_locations: Dict[str, List[str]] = {}

        for s1, s2 in split_pairs:
            pair_key = f"{s1}_vs_{s2}"
            
            img_overlap = list(image_ids_by_split[s1] & image_ids_by_split[s2])
            if img_overlap:
                leaked_images[pair_key] = img_overlap
                
            hash_overlap = list(hashes_by_split[s1] & hashes_by_split[s2])
            if hash_overlap:
                leaked_hashes[pair_key] = hash_overlap

            spec_overlap = list(specimens_by_split[s1] & specimens_by_split[s2])
            if spec_overlap:
                leaked_specimens[pair_key] = spec_overlap

            ses_overlap = list(sessions_by_split[s1] & sessions_by_split[s2])
            if ses_overlap:
                leaked_sessions[pair_key] = ses_overlap

            loc_overlap = list(locations_by_split[s1] & locations_by_split[s2])
            if loc_overlap:
                leaked_locations[pair_key] = loc_overlap

        has_critical_leakage = bool(leaked_images or leaked_hashes or leaked_specimens or leaked_sessions)
        
        return {
            "total_records": len(self.records),
            "duplicate_image_ids": duplicate_image_ids,
            "duplicate_hashes": duplicate_hashes,
            "has_duplicate_images": bool(duplicate_image_ids or duplicate_hashes),
            "missing_metadata": {
                "missing_image_ids": missing_img_ids,
                "missing_hashes": missing_hashes,
                "missing_sessions": missing_sessions,
                "missing_locations": missing_locations
            },
            "leaked_images_across_splits": leaked_images,
            "leaked_hashes_across_splits": leaked_hashes,
            "leaked_specimens_across_splits": leaked_specimens,
            "leaked_sessions_across_splits": leaked_sessions,
            "leaked_locations_across_splits": leaked_locations,
            "has_critical_leakage": has_critical_leakage,
            "leakage_status": "CRITICAL_LEAKAGE_DETECTED" if has_critical_leakage else "CLEAN_ISOLATED"
        }

    def audit_perceptual_duplicates(self, max_hamming_distance: int = 4) -> List[Dict[str, Any]]:
        """
        Screens dataset for perceptual near-duplicate candidate pairs (e.g. repeated burst shots, re-compression).
        STRICT PRINCIPLE: This NEVER deletes images. It generates an advisory review report.
        Biologically similar but distinct leaves must NOT be marked confirmed duplicates without pathologist review.
        """
        candidates: List[Dict[str, Any]] = []
        hashes: List[Tuple[str, str, Optional[int]]] = []

        for r in self.records:
            img_id = r.get("image_id", "")
            path = r.get("file_path", "")
            if path and os.path.exists(path):
                h = compute_dhash(path)
                if h is not None:
                    hashes.append((img_id, path, h))

        n = len(hashes)
        for i in range(n):
            id1, p1, h1 = hashes[i]
            for j in range(i + 1, n):
                id2, p2, h2 = hashes[j]
                dist = hamming_distance(h1, h2)
                if dist <= max_hamming_distance:
                    candidates.append({
                        "image_id_1": id1,
                        "image_id_2": id2,
                        "path_1": p1,
                        "path_2": p2,
                        "hamming_distance": dist,
                        "similarity_status": "PERCEPTUAL_NEAR_DUPLICATE_CANDIDATE",
                        "requires_human_pathologist_review": True,
                        "action_taken": "NONE_ADVISORY_ONLY"
                    })

        return candidates
