import sys
sys.path.insert(0, ".")
from PIL import Image
from gari_inference_engine import GariInferenceEngine

engine = GariInferenceEngine()

fixtures = ["test_leaf.jpg", "scratch/valid_leaf.jpg"]

for img_path in fixtures:
    img = Image.open(img_path)
    print(f"\n=======================================================")
    print(f"=== Image: {img_path} (size: {img.size}) ===")
    print(f"=======================================================")
    
    # Test Tomato
    res_tomato = engine.predict(img, crop_id="Tomato", mode="manual")
    print(f"  Tomato: prediction='{res_tomato.get('prediction')}' | conf={res_tomato.get('confidence')}")
    if "top_predictions" in res_tomato and res_tomato["top_predictions"]:
        top1 = res_tomato["top_predictions"][0]
        print(f"    Top1 class_id: '{top1.get('class_id')}', label: '{top1.get('label')}', conf: {top1.get('confidence')}")
        
    # Test Coffee
    res_coffee = engine.predict(img, crop_id="Coffee", mode="manual")
    print(f"  Coffee: prediction='{res_coffee.get('prediction')}' | conf={res_coffee.get('confidence')}")
    if "top_predictions" in res_coffee and res_coffee["top_predictions"]:
        top1 = res_coffee["top_predictions"][0]
        print(f"    Top1 class_id: '{top1.get('class_id')}', label: '{top1.get('label')}', conf: {top1.get('confidence')}")

engine.unload_all()
