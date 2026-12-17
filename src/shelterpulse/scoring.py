"""Explainable priority score (0-100).  OWNER: M3 (weights reviewed by whole team)"""
W = {"vuln": 0.35, "exposure": 0.30, "waiting": 0.15, "cover": 0.12, "repeat": 0.08}
COVER = {"open": 1.0, "partial": 0.5, "enclosed": 0.2}


def vulnerability(r):
    f = []
    if r.get("age_group") == "elderly":
        f.append(1.0)
    if r.get("age_group") == "child" or r.get("with_child"):
        f.append(1.0)
    if r.get("injured_or_unwell"):
        f.append(1.0)
    if r.get("gender") == "female" and r.get("group_size", 1) == 1:
        f.append(0.8)
    if not f:
        return 0.3
    return min(1.0, max(f) + 0.1 * (len(f) - 1))


def exposure(min_app_temp_6h, wind_kmh=0.0, fog=False):
    e = max(0.0, min(1.0, (15.0 - min_app_temp_6h) / 13.0))  # 15C -> 0, 2C -> 1
    if wind_kmh > 15 or fog:
        e = min(1.0, e + 0.15)
    return e


def score(report, wx, minutes_waiting):
    parts = {
        "vuln": vulnerability(report),
        "exposure": exposure(wx["min_app_temp_6h"], wx.get("wind", 0), wx.get("fog", False)),
        "waiting": min(max(minutes_waiting, 0) / 60.0, 1.0),
        "cover": COVER.get(report.get("cover_type", "open"), 1.0),
        "repeat": 1.0 if report.get("repeat_sighting") else 0.0,
    }
    pts = {k: round(100 * W[k] * v, 1) for k, v in parts.items()}
    total = round(sum(pts.values()), 1)
    critical = wx["min_app_temp_6h"] < 4 and bool(report.get("injured_or_unwell"))
    return {"score": 100.0 if critical else total, "critical": critical, "breakdown": pts}


def explain(result, report, wx, minutes_waiting):
    b = result["breakdown"]
    bits = [f"Vulnerability {b['vuln']:.0f}", f"Exposure {b['exposure']:.0f} ({wx['min_app_temp_6h']:.0f}C)",
            f"Waiting {b['waiting']:.0f} ({minutes_waiting:.0f} min)", f"Cover {b['cover']:.0f} ({report.get('cover_type')})"]
    if b["repeat"]:
        bits.append(f"Repeat {b['repeat']:.0f}")
    return f"{result['score']:.0f} = " + " + ".join(bits)
