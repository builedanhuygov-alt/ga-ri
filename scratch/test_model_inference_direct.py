import sys
import time
import io
from pathlib import Path
from PIL import Image

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gari_inference_engine import GariInferenceEngine

def main():
    print("[1] Initializing GariInferenceEngine...")
    engine = GariInferenceEngine(models_dir=Path('models'))
    print(f"[*] Discovered models count: {len(engine.registry)}")
    
    # Create test leaf image
    img = Image.new('RGB', (224, 224), color=(34, 139, 34))
    buf = io.BytesIO()
    img.save(buf, format='JPEG')
    img_bytes = buf.getvalue()
    
    # Real test inference on Coffee crop
    print("[2] Running real inference on Coffee crop...")
    t0 = time.perf_counter()
    res = engine.predict(img_bytes, crop_id='Coffee', mode='manual')
    elapsed_ms = (time.perf_counter() - t0) * 1000
    
    print(f"[*] Inference completed in {elapsed_ms:.2f} ms")
    print(f"[*] Status: {res.get('status')}")
    print(f"[*] Validation: {res.get('validation')}")
    print(f"[*] Predicted disease: {res.get('prediction')}")
    print(f"[*] Confidence: {res.get('confidence')}")
    print(f"[*] Model ID: {res.get('model_id')}")

if __name__ == "__main__":
    main()
