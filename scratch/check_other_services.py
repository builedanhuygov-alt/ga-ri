import os

services = [
    'gari_farm_management', 'gari_tasks', 'gari_experts', 'gari_community',
    'gari_farm_map', 'gari_farm_3d', 'gari_host_service', 'gari_gis_service',
    'gari_weather_service', 'gari_satellite_service', 'gari_risk_engine',
    'gari_digital_twin', 'gari_smart_alerts', 'gari_intelligence_reports',
    'gari_agent_orchestrator', 'gari_smart_calendar'
]

for s in services:
    fn = f"{s}.py"
    if os.path.exists(fn):
        with open(fn, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            ways = []
            if 'gari_database' in content: ways.append('gari_database')
            if 'sqlite3.connect' in content: ways.append('sqlite3.connect')
            if 'disease_detector.db' in content: ways.append('hardcoded_db')
            print(f"{s}: {ways}")
