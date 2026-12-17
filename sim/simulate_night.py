"""Synthetic cold-night report generator (clearly labelled synthetic).  OWNER: M2"""
import datetime as dt
import random

HOTSPOTS = {  # approximate centres; reports scatter ~1 km around them
    "kashmere_gate": (28.667, 77.228), "old_delhi_rly": (28.661, 77.227), "nizamuddin": (28.589, 77.253),
    "aiims_area": (28.567, 77.210), "anand_vihar": (28.646, 77.316), "jama_masjid": (28.651, 77.233),
    "sarai_kale_khan": (28.589, 77.258), "new_delhi_rly": (28.643, 77.219),
}


def make_reports(n, seed=0, start=None):
    rnd = random.Random(seed)
    start = start or dt.datetime.now(dt.timezone.utc)
    out = []
    for i in range(n):
        lat, lon = rnd.choice(list(HOTSPOTS.values()))
        age = rnd.choices(["adult", "elderly", "child"], [0.65, 0.28, 0.07])[0]
        family = rnd.random() < 0.12
        out.append({
            "report_id": f"sim_{seed}_{i}", "lat": lat + rnd.gauss(0, 0.008), "lon": lon + rnd.gauss(0, 0.008),
            "age_group": age, "gender": rnd.choices(["male", "female"], [0.8, 0.2])[0],
            "group_size": rnd.randint(2, 4) if family else 1, "is_family": family,
            "with_child": family and rnd.random() < 0.6, "injured_or_unwell": rnd.random() < 0.1,
            "cover_type": rnd.choices(["open", "partial", "enclosed"], [0.6, 0.3, 0.1])[0],
            "repeat_sighting": rnd.random() < 0.15,
            "created_at": (start - dt.timedelta(minutes=rnd.randint(0, 90))).isoformat(),
            "synthetic": True,
        })
    return out


def cold_wave_profile(hours=10, start_temp=9.0, low=3.0):
    """Feels-like temperature per hour from 8 PM: falls to `low` by ~4 AM."""
    return [round(start_temp - (start_temp - low) * min(1, h / 8), 1) for h in range(hours)]
