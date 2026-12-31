import sys
from pathlib import Path

sys.path.insert(0, str(Path("auth-server")))
sys.path.insert(0, str(Path(".")))

# Inspect auth-server routes
auth_routes = []
try:
    from app.main import app as auth_app
    for route in auth_app.routes:
        methods = list(getattr(route, "methods", []))
        path = getattr(route, "path", str(route))
        auth_routes.append({"path": path, "methods": methods, "name": getattr(route, "name", "")})
except Exception as e:
    auth_routes.append({"error": str(e)})

# Inspect api_server routes
api_routes = []
try:
    from api_server import app as main_app
    for route in main_app.routes:
        methods = list(getattr(route, "methods", []))
        path = getattr(route, "path", str(route))
        api_routes.append({"path": path, "methods": methods, "name": getattr(route, "name", "")})
except Exception as e:
    api_routes.append({"error": str(e)})

import json
with open("scratch/api_inventory.json", "w", encoding="utf-8") as f:
    json.dump({
        "auth_server_routes_count": len(auth_routes),
        "auth_server_routes": auth_routes,
        "main_api_server_routes_count": len(api_routes),
        "main_api_server_routes": api_routes
    }, f, indent=2)

print(f"[+] Auth Server Routes: {len(auth_routes)}")
print(f"[+] Main API Server Routes: {len(api_routes)}")
