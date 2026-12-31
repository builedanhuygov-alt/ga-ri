import sys
sys.path.insert(0, ".")
from PIL import Image
from pathlib import Path
from gari_inference_engine import GariInferenceEngine

engine = GariInferenceEngine()
samples_dir = Path("data/test_samples_17")
for p in sorted(samples_dir.glob("*.jpg")):
    img = Image.open(p)
    gate_res = engine.evaluate_crop_validation_gate(img)
    dec = gate_res.get("decision", "UNKNOWN")
    score = gate_res.get("score", 0.0)
    rule = gate_res.get("rule", "none")
    print(f"{p.name:25s} | decision: {dec:15s} | score: {score:.3f} | rule: {rule}")
engine.unload_all()
