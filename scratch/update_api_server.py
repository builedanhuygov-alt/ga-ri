import sys

def main():
    with open('api_server.py', 'rb') as f:
        raw = f.read()

    # Normalize CRLF
    newline = b'\r\n' if b'\r\n' in raw else b'\n'
    content = raw.decode('utf-8')

    target1 = '@app.get("/admin", response_class=HTMLResponse)\r\nasync def admin_page():\r\n    return FileResponse(FRONTEND2_DIR / "admin.html")'
    if target1 not in content:
        target1 = '@app.get("/admin", response_class=HTMLResponse)\nasync def admin_page():\n    return FileResponse(FRONTEND2_DIR / "admin.html")'

    assert target1 in content, "target1 not found in api_server.py"

    replacement1 = target1 + """


@app.get("/admin/infrastructure", response_class=HTMLResponse)
async def admin_infrastructure_page():
    infra_path = FRONTEND2_DIR / "admin-infrastructure.html"
    if infra_path.exists():
        return FileResponse(infra_path)
    return FileResponse(FRONTEND2_DIR / "admin.html")"""
    if newline == b'\r\n':
        replacement1 = replacement1.replace('\n', '\r\n')

    content = content.replace(target1, replacement1, 1)

    target2 = '        "audit_logs": logs\r\n    }'
    if target2 not in content:
        target2 = '        "audit_logs": logs\n    }'

    assert target2 in content, "target2 not found in api_server.py"

    infra_endpoints = target2 + """


# -----------------------------------------------------------------------------
# EPIC E11: GARI Hosting & Infrastructure Control Center Endpoints
# -----------------------------------------------------------------------------

@app.get("/api/admin/infrastructure/status")
@app.get("/api/v1/admin/infrastructure/status")
async def get_admin_infrastructure_status_api(
    admin_user: Dict[str, Any] = Depends(get_current_admin_user)
):
    from gari_infrastructure_service import InfrastructureTelemetryService
    report = InfrastructureTelemetryService.get_full_infrastructure_report()
    return report


@app.post("/api/admin/infrastructure/probe")
@app.post("/api/v1/admin/infrastructure/probe")
async def trigger_admin_infrastructure_probe_api(
    admin_user: Dict[str, Any] = Depends(get_current_admin_user)
):
    from gari_infrastructure_service import InfrastructureTelemetryService
    report = InfrastructureTelemetryService.get_full_infrastructure_report()
    return {
        "success": True,
        "message": "Đã hoàn thành kiểm tra hạ tầng toàn diện.",
        "admin": admin_user.get("email"),
        "report": report
    }"""
    if newline == b'\r\n':
        infra_endpoints = infra_endpoints.replace('\n', '\r\n')

    content = content.replace(target2, infra_endpoints, 1)

    with open('api_server.py', 'wb') as f:
        f.write(content.encode('utf-8'))
    print("SUCCESS: api_server.py updated with infrastructure endpoints.")

if __name__ == "__main__":
    main()
