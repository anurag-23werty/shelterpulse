"""Rescue teams and where they operate.  OWNER: M1

Official sources: "Winter Rescue Teams & NGO details for Winter Action Plan 2025-26" and "Winter Action Plan 2025-26".
Both are scans, read by hand. The plan gives one vehicle per team, 10 PM to 4 AM, each team staying in its own
shelter cluster. The team list also names drivers and phone numbers: deliberately not recorded here.
A team's base is the capacity-weighted centre of the active shelters in its cluster.
"""
import re

SOURCE = "https://delhishelterboard.in/main/wp-content/uploads/2025/11/Rescue-Teams-2025-26.pdf"
CLUSTERS = (1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15, 16)     # no team is listed for cluster 8
SHIFT_START_H, SHIFT_HOURS = 22, 6
FIELDS = ["team_id", "cluster", "lat", "lon", "shelters", "capacity"]


def table(shelters, active):
    out = []
    for c in CLUSTERS:
        mine = [s for s in shelters if s["shelter_code"] in active and s.get("lat") and s.get("capacity")
                and re.fullmatch(rf"cluster\s*-\s*0*{c}", (s.get("group") or "").strip(), re.I)]
        if mine:
            cap = sum(s["capacity"] for s in mine)
            out.append({"team_id": f"team_{c}", "cluster": c, "shelters": len(mine), "capacity": cap,
                        "lat": round(sum(s["lat"] * s["capacity"] for s in mine) / cap, 5),
                        "lon": round(sum(s["lon"] * s["capacity"] for s in mine) / cap, 5)})
    return out
