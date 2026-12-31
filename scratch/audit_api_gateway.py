import os
import re
import json

def audit_routes(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    # Matches @app.get("/...", @router.post("/...", etc.
    pattern = r'@(?:app|router)\.(get|post|put|patch|delete)\(\s*["\']([^"\']+)["\']'
    routes = []
    for match in re.finditer(pattern, content):
        routes.append({
            "method": match.group(1).upper(),
            "path": match.group(2)
        })
    return routes

def main():
    api_routes = audit_routes("api_server.py")
    auth_routes = []
    auth_routes_dir = "auth-server/app/routes"
    for rf in os.listdir(auth_routes_dir):
        if rf.endswith(".py"):
            auth_routes.extend(audit_routes(os.path.join(auth_routes_dir, rf)))

    print(json.dumps({
        "api_server_routes_count": len(api_routes),
        "auth_server_routes_count": len(auth_routes),
        "sample_api_routes": api_routes[:10],
        "sample_auth_routes": auth_routes[:10]
    }, indent=2))

if __name__ == "__main__":
    main()
