import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gari_inference_engine import GariInferenceEngine

eng = GariInferenceEngine()
print(f"Registry count: {len(eng.registry)}")
unique_weight_paths = set()

rows = []
for k, entry in sorted(eng.registry.items()):
    wpath = getattr(entry, "weight_path", None)
    if not wpath or not wpath.exists():
        wpath = entry.directory / "best.pt"
    if wpath.exists():
        unique_weight_paths.add(str(wpath.resolve()))
    rows.append((k, entry.directory.name, entry.arch, wpath.name if wpath.exists() else "MISSING"))

for k, dname, arch, wname in rows:
    print(f"{k:24s} -> {dname:20s} ({arch:28s}) | {wname}")

print(f"\nTotal unique physical weight files: {len(unique_weight_paths)}")
