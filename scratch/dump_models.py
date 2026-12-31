import sys
sys.path.insert(0, ".")
import gari_inference_engine

models = gari_inference_engine.engine.list_models()
with open('scratch/models_inventory.txt', 'w', encoding='utf-8') as f:
    f.write(f"Total Models: {len(models)}\n")
    for i, m in enumerate(models):
        f.write(f"{i+1:02d} | {m['crop_id']} | {m['crop_name']} | {m['arch']} | {m['framework']} | {m['classes_count']} classes | {m['weight_size_mb']} MB | acc={m['accuracy']}\n")
print(f"Inventory written: {len(models)} models.")
