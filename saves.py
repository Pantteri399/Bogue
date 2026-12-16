"""One local Rogue slot. Rebuild the dungeon with the newly joined party."""
import json
import math
import random
from pathlib import Path

import forge

SLOT = Path.home() / ".bogue" / "rogue.json"
FIELDS = ("level", "xp", "kills", "job", "holy", "void", "blessings")


def save(run):
    players = []
    for p in run.g.players:
        b = p.build
        players.append(dict(
            {key: getattr(b, key) for key in FIELDS},
            ranks=b.ranks, bag=b.bag, refresh=getattr(b, "refresh", False),
            hp=p.hp if p.alive else 0,
        ))
    data = dict(version=1, difficulty=run.g.level, round=run.round,
                defeated=sorted(run.defeated), players=players)
    SLOT.parent.mkdir(parents=True, exist_ok=True)
    temp = SLOT.with_suffix(".tmp")
    temp.write_text(json.dumps(data, allow_nan=False), encoding="utf8")
    temp.replace(SLOT)


def valid(data, max_players=4):
    if (data["version"] != 1 or type(data["difficulty"]) is not int
            or data["difficulty"] not in range(4)
            or type(data["round"]) is not int or not 1 <= data["round"] <= 100000
            or not isinstance(data["defeated"], list)
            or not all(isinstance(k, str) for k in data["defeated"])
            or not isinstance(data["players"], list) or not 1 <= len(data["players"]) <= max_players):
        return False
    for p in data["players"]:
        if p["job"] is not None and p["job"] not in forge.CLASSES:
            return False
        if not all(type(p[k]) is bool for k in ("holy", "void", "refresh")):
            return False
        if (not isinstance(p["blessings"], list) or len(p["blessings"]) > forge.LAST_BLESSING
                or any(k not in forge.BLESSINGS for k in p["blessings"])
                or any(p["blessings"].count(k) > cap for k, cap in forge.BLESSING_LIMITS.items())):
            return False
        if not isinstance(p["bag"], dict) or not isinstance(p["ranks"], dict):
            return False
        if not all(type(n) is int and 0 <= n < 10**9
                   for n in (p["level"], p["kills"], p["xp"], *p["ranks"].values())):
            return False
        if not 1 <= p["level"] <= 50000:
            return False
        if not all(math.isfinite(n) and n >= 0 for n in (p["hp"], *p["bag"].values())):
            return False
        if any(p["ranks"].get(k, 0) > 2 for k in ("Dash distance", "Dash cooldown")):
            return False
    return True


def load():
    try:
        data = json.loads(SLOT.read_text(encoding="utf8"))
        if valid(data):
            return data
    except FileNotFoundError:
        raise
    except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
        pass
    raise ValueError("Invalid Rogue save")


def restore(run, data):
    run.round = data["round"] - 1
    run.defeated.update(data["defeated"])
    missed = min(run.round, forge.LAST_BLESSING)
    for i, b in enumerate(run.builds):
        if i < len(data["players"]):
            saved = data["players"][i]
            for key in FIELDS:
                setattr(b, key, saved[key])
            b.blessings = b.blessings.copy()
            b.bag.update(saved["bag"])
            b.ranks.update(saved["ranks"])
            if b.job == "Alchemist":
                for old, new in (("Deep freeze", "Stabilizer"), ("Frost ring", "Spillover")):
                    if old in b.ranks:
                        b.ranks[new] = max(b.ranks[new], b.ranks.pop(old))
            b.refresh = saved["refresh"]
            forge.grant_mastery(b)
        else:
            b.blessings = ["Mastery"] * min(2, missed)
            while len(b.blessings) < missed:
                pool = [k for k in forge.BLESSINGS if forge.blessing_available(b, k)]
                b.blessings.append(random.choice(pool))


def resume(run, data):
    g = run.g
    for i, p in enumerate(g.players):
        if i < len(data["players"]):
            # Older saves may include the retired level-based HP bonus.
            p.hp = min(p.build.maxhp, data["players"][i]["hp"] or 3)
        else:
            p.hp = p.build.maxhp
    if run.round > 2 and any(not b.job for b in run.builds):
        g.mode = "Shop"
        run.choosing_classes = True
        for b in run.builds:
            b.ready = bool(b.job)
            b.stage = "Confirm" if b.ready else "Class"
            b.reward_round = run.round - 1
            forge.roll(b)
