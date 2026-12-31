import json
from pathlib import Path

models_dir = Path("models")
model_data = []

for p in sorted(models_dir.iterdir()):
    if p.is_dir() and p.name != "__pycache__":
        files = list(p.rglob("*"))
        total_sz = sum(f.stat().st_size for f in files if f.is_file())
        safetensors = [f.name for f in files if f.name.endswith(".safetensors")]
        configs = [f.name for f in files if f.name.endswith(".json")]
        pth = [f.name for f in files if f.name.endswith(".pth") or f.name.endswith(".pt")]
        onnx = [f.name for f in files if f.name.endswith(".onnx")]
        
        # Read config.json if available
        arch = "unknown"
        cfg_path = p / "config.json"
        if cfg_path.exists():
            try:
                cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                arch = cfg.get("architectures", [cfg.get("model_type", "unknown")])[0]
            except Exception:
                pass

        model_data.append({
            "name": p.name,
            "size_mb": round(total_sz / (1024 * 1024), 2),
            "arch": arch,
            "safetensors": len(safetensors),
            "pth": len(pth),
            "onnx": len(onnx),
            "configs": configs
        })

print(f"Total model directories: {len(model_data)}")
for m in model_data:
    fmts = []
    if m['safetensors']: fmts.append(f"safetensors({m['safetensors']})")
    if m['pth']: fmts.append(f"pth({m['pth']})")
    if m['onnx']: fmts.append(f"onnx({m['onnx']})")
    print(f"{m['name']:35} : {m['size_mb']:7.2f} MB | {m['arch']:25} | {', '.join(fmts)}")

Path("scratch/model_inventory.json").write_text(json.dumps(model_data, indent=2), encoding="utf-8")
