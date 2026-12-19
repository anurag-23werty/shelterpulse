"""Checks a new rescue call before it is saved. One bad record would break the queue for every coordinator."""
MAX_GROUP = 4                                        # seats in one team's vehicle
AREA = {"lat": (28.35, 28.95), "lon": (76.80, 77.40)}   # Delhi and its edges
CHOICES = {"age_group": ("child", "adult", "elderly"), "gender": ("male", "female", "other", "unknown"),
           "cover_type": ("open", "partial", "enclosed")}
FLAGS = ("is_family", "with_child", "injured_or_unwell", "repeat_sighting")


def parse(body):
    """Known fields only: no names, phone numbers or notes can be stored by mistake."""
    if not isinstance(body, dict):
        raise ValueError("Call details are required")
    out = {}
    for key, (low, high) in AREA.items():
        value = body.get(key)
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError("Choose a location in Delhi")
        out[key] = round(float(value), 5)
    for key, allowed in CHOICES.items():
        if body.get(key) not in allowed:
            raise ValueError(f"{key} must be one of: {', '.join(allowed)}")
        out[key] = body[key]
    size = body.get("group_size")
    if type(size) is not int or not 1 <= size <= MAX_GROUP:
        raise ValueError(f"group_size must be from 1 to {MAX_GROUP}: one team carries {MAX_GROUP} people")
    out["group_size"] = size
    for key in FLAGS:
        if type(body.get(key, False)) is not bool:
            raise ValueError(f"{key} must be true or false")
        out[key] = body.get(key, False)
    if out["is_family"] and (size < 2 or out["age_group"] == "child"):
        raise ValueError("A family needs at least two people, including an adult")
    if out["with_child"] and size < 2:
        raise ValueError("A person with a child is a group of at least two")
    return out
