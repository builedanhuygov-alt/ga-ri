import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding='utf-8')
import gari_database
import gari_farm_management
import gari_smart_calendar
import gari_tasks

print("[*] Testing Multi-Farm Calendar Engine...")

# Check or create Farm 1: Gia Lai Coffee
f1_data = {
    "name": "Vườn Cà phê Đắk Đoa — Gia Lai",
    "province": "Gia Lai",
    "location": "Xã Nam Yang, Huyện Đắk Đoa, Gia Lai",
    "primary_crop": "Coffee",
    "variety": "Robusta TR4",
    "area_hectare": 2.5,
    "tree_age_years": 4.5,
    "growth_stage": "Hãm nước & Phân hóa mầm hoa (Tháng 12 - Tháng 1)",
    "latitude": 13.9833,
    "longitude": 108.0000,
    "altitude_m": 750.0,
    "terrain": "Đồi dốc thoai thoải bazan",
    "water_source": "Hồ thủy lợi & Giếng khoan",
    "irrigation_type": "Tưới nhỏ giọt bù áp Israel"
}
f1 = gari_farm_management.create_farm_ext(f1_data, user_id=1)
print(f"[+] Farm 1 created/loaded: ID={f1['id']}, Name='{f1['name']}', Crop='{f1['primary_crop']}', Stage='{f1.get('growth_stage')}'")

# Check or create Farm 2: Dak Lak Pepper
f2_data = {
    "name": "Vườn Hồ tiêu Cư M'gar — Đắk Lắk",
    "province": "Đắk Lắk",
    "location": "Xã Ea Kpam, Huyện Cư M'gar, Đắk Lắk",
    "primary_crop": "Pepper",
    "variety": "Tiêu Vĩnh Linh ghép trâu",
    "area_hectare": 1.2,
    "tree_age_years": 2.0,
    "growth_stage": "Sinh trưởng cơi tược & Làm sạch tán trụ",
    "latitude": 12.6667,
    "longitude": 108.0500,
    "altitude_m": 500.0,
    "terrain": "Bằng phẳng đất đỏ bazan",
    "water_source": "Giếng khoan sâu 80m",
    "irrigation_type": "Tưới phun sương dưới gốc"
}
f2 = gari_farm_management.create_farm_ext(f2_data, user_id=1)
print(f"[+] Farm 2 created/loaded: ID={f2['id']}, Name='{f2['name']}', Crop='{f2['primary_crop']}', Stage='{f2.get('growth_stage')}'")

# Generate schedules for both
s1 = gari_smart_calendar.SmartFarmingScheduleEngine.generate_seasonal_schedule_for_farm(f1, user_id=1)
s2 = gari_smart_calendar.SmartFarmingScheduleEngine.generate_seasonal_schedule_for_farm(f2, user_id=1)

print(f"[+] Farm 1 generated tasks count: {len(s1)}")
for t in s1[:3]:
    print(f"    - [{t['due_date']}] {t['title']} ({t['task_type']} | {t['priority']})")

print(f"[+] Farm 2 generated tasks count: {len(s2)}")
for t in s2[:3]:
    print(f"    - [{t['due_date']}] {t['title']} ({t['task_type']} | {t['priority']})")

# Test data isolation: tasks for f1 must not contain tasks for f2
f1_tasks = gari_tasks.list_tasks(user_id=1, farm_id=f1["id"])["tasks"]
f2_tasks = gari_tasks.list_tasks(user_id=1, farm_id=f2["id"])["tasks"]

f1_ids = {t["id"] for t in f1_tasks}
f2_ids = {t["id"] for t in f2_tasks}
assert f1_ids.isdisjoint(f2_ids), "ERROR: Tasks leaked between Farm 1 and Farm 2!"
print(f"[+] STRICT DATA ISOLATION VERIFIED: {len(f1_ids)} tasks in Farm 1 vs {len(f2_ids)} tasks in Farm 2, intersection is empty.")
