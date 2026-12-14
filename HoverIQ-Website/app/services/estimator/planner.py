"""Validate the backlog and plan 2-week sprints (at most N stories per sprint)."""
from __future__ import annotations

import math
import re

from ...utils import setting_bool, setting_float
from .rules import snap

PRIORITY_ORDER = {"Must": 0, "Should": 1, "Could": 2}


def validate(backlog: dict) -> tuple[dict, list[str]]:
    """Split stories above the point cap and remove duplicates. Returns (backlog, notes)."""
    cap = int(setting_float("est.max_story_points", 8))
    notes: list[str] = []
    for epic in backlog["epics"]:
        seen, out = set(), []
        for st in epic["stories"]:
            key = re.sub(r"\W+", "", st["title"].lower())
            if key in seen:
                notes.append(f"Removed duplicate story '{st['title']}'")
                continue
            seen.add(key)
            if st["points"] > cap:
                half = snap(math.ceil(st["points"] / 2))
                half = min(half, cap)
                for i in (1, 2):
                    part = dict(st)
                    part["id"] = f"{st['id']}.{i}"
                    part["title"] = f"{st['title']} (part {i} of 2)"
                    part["points"] = half
                    part["tasks"] = [dict(t, hours=round(t.get("hours", 0) / 2, 1)) for t in st.get("tasks", [])]
                    out.append(part)
                notes.append(f"Split '{st['title']}' ({st['points']} points) into two stories")
            else:
                out.append(st)
        epic["stories"] = out
    return backlog, notes


def plan(backlog: dict, squads: int = 1, excluded: set[str] | None = None) -> dict:
    """Return {"sprints": [...], "optional": [...], "build_sprints", "total_sprints", "weeks"}."""
    excluded = excluded or set()
    per_sprint = int(setting_float("est.max_stories_per_sprint", 6)) * max(1, squads)
    use_s0, use_hard = setting_bool("est.sprint0", True), setting_bool("est.hardening", True)
    sprint_weeks = max(1, round(setting_float("est.sprint_days", 10) / 5))

    s0, hard, build, optional = [], [], [], []
    epics_sorted = sorted(backlog["epics"], key=lambda e: PRIORITY_ORDER.get(e.get("priority", "Must"), 0))
    for epic in epics_sorted:
        for st in epic["stories"]:
            if st["id"] in excluded:
                continue
            ref = {"id": st["id"], "title": st["title"], "points": st["points"], "epic": epic["title"],
                   "priority": st.get("priority", "Must")}
            if st.get("priority") == "Could" or st.get("optional"):
                optional.append(ref)
            elif st.get("phase") == "sprint0" and use_s0:
                s0.append(ref)
            elif st.get("phase") == "hardening" and use_hard:
                hard.append(ref)
            else:
                build.append(ref)
    build.sort(key=lambda r: PRIORITY_ORDER.get(r["priority"], 0))

    sprints = []
    if use_s0:
        sprints.append({"no": 0, "name": "Sprint 0: set-up", "kind": "setup", "stories": s0})
    n_build = math.ceil(len(build) / per_sprint) if build else 0
    for i in range(n_build):
        chunk = build[i * per_sprint:(i + 1) * per_sprint]
        sprints.append({"no": i + 1, "name": f"Sprint {i + 1}", "kind": "build", "stories": chunk})
    if use_hard:
        sprints.append({"no": n_build + 1, "name": f"Sprint {n_build + 1}: hardening and go-live",
                        "kind": "hardening", "stories": hard})
    for s in sprints:
        s["points"] = sum(x["points"] for x in s["stories"])
    total = len(sprints)
    return {"sprints": sprints, "optional": optional, "build_sprints": n_build, "total_sprints": total,
            "weeks": total * sprint_weeks, "per_sprint_capacity": per_sprint, "squads": max(1, squads),
            "optional_sprints": math.ceil(len(optional) / per_sprint) if optional else 0}
