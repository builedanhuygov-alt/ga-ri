import sys
import os
import inspect
from pathlib import Path

WORKSPACE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(WORKSPACE_DIR))

import tests.test_crop_scope_gate as mod

passed = 0
failed = 0
errors = []

for name, obj in inspect.getmembers(mod):
    if name.startswith("test_") and callable(obj):
        print(f"Running {name}...", end=" ")
        try:
            obj()
            print("PASS")
            passed += 1
        except Exception as e:
            print(f"FAIL: {e}")
            failed += 1
            errors.append((name, str(e)))

print(f"\nSummary: {passed} PASSED, {failed} FAILED out of {passed + failed} tests.")
if errors:
    print("\nFailed Tests:")
    for name, err in errors:
        print(f"- {name}: {err}")
