"""Deterministically expand the five hand-authored simulated shelters to 20."""
import json
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "data" / "refuar-shelters.json"
items = json.loads(path.read_text(encoding="utf-8"))[:5]
names = ["Andheri Relief School", "Bandra Transit Centre", "Kurla Community Hall",
         "Dadar Ward Camp", "Chembur Civic Shelter", "Sion Municipal School",
         "Worli Relief Hall", "Mahim Family Centre", "Powai Community Camp",
         "Ghatkopar Ward Shelter", "Vikhroli Transit Hall", "Santacruz Relief Centre",
         "Khar Community School", "Byculla Civic Camp", "Colaba Relief Hall"]
for index, name in enumerate(names, start=6):
    capacity = 60 + (index * 17) % 90
    occupied = min(capacity, 25 + (index * 19) % 105)
    items.append({"shelterId": f"SH{index:03d}", "name": name,
                  "latitude": round(19.01 + (index % 5) * .027, 4),
                  "longitude": round(72.81 + (index // 5) * .034, 4),
                  "totalCapacity": capacity, "occupied": occupied,
                  "status": "FULL" if occupied == capacity else "OPEN",
                  "facilities": {"medicalAid": index % 3 == 0, "wheelchairAccessible": index % 2 == 0,
                                 "drinkingWater": True, "sanitation": True},
                  "resources": {"foodServings": 20 + (index * 11) % 100,
                                "waterLitres": 50 + (index * 23) % 200,
                                "blankets": 15 + (index * 7) % 100},
                  "verified": True, "lastUpdated": "2026-12-18T09:00:00Z", "version": 0})
path.write_text(json.dumps(items, indent=2) + "\n", encoding="utf-8")
print(f"Wrote {len(items)} simulated shelters")
