from pathlib import Path

p = Path("api_server.py")
text = p.read_text(encoding="utf-8")

old = """@app.get("/api/farms")
async def get_farms(
    status: Optional[str] = "active",
    org_id: Optional[int] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):"""

new = """@app.get("/api/farms")
async def get_farms(
    status: Optional[str] = "active",
    org_id: Optional[int] = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional)
):"""

if old in text:
    text = text.replace(old, new, 1)
    text = text.replace('farms = gari_farm_management.list_farms_ext(user_id=current_user["id"]', 'user_id = current_user["id"] if current_user else 1\n    farms = gari_farm_management.list_farms_ext(user_id=user_id', 1)
    p.write_text(text, encoding="utf-8")
    print("Patched get_farms successfully (LF)")
else:
    old_crlf = old.replace("\n", "\r\n")
    new_crlf = new.replace("\n", "\r\n")
    if old_crlf in text:
        text = text.replace(old_crlf, new_crlf, 1)
        text = text.replace('farms = gari_farm_management.list_farms_ext(user_id=current_user["id"]', 'user_id = current_user["id"] if current_user else 1\r\n    farms = gari_farm_management.list_farms_ext(user_id=user_id', 1)
        p.write_text(text, encoding="utf-8")
        print("Patched get_farms successfully (CRLF)")
    else:
        print("Could not find old signature in api_server.py")
