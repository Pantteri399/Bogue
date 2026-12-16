"""Integration checks for the browser adapter. Run with python browser_engine_checks.py."""
import json
from pathlib import Path
import tempfile

import encounters
import forge
import web_engine as web


def play(count=1, mode="Rogue", save=None):
    config = dict(seats=list(range(count)), seed=39, mode=mode, level=1, save=save)
    return json.loads(web.start(json.dumps(config), count-1))


def check():
    for count in (1, 4, 10):
        for mode in ("Rogue", "Classic"):
            state = play(count, mode)
            g = web.g
            assert len(g.players) == (max(4, count) if not g.run else count)
            assert all(p.pos in g.floor - g.crates for p in g.players)
            assert len(set(p.pos for p in g.players)) == len(g.players)
            keys = [[0, 0, 1, 0, 0]] * count
            web.advance(json.dumps([[keys, []]]))
            assert len(g.bombs) == count
            digest = web.digest()
            assert len(web.paint()) == 1280 * 720 * 4
            compact = web.paint(compact=True, fast=True)
            assert len(compact) == 920 * 720 * 4
            assert web.paint(compact=True, fast=False) is compact
            assert web.digest() == digest
            if g.run:
                assert 12 <= state["rooms"] <= 20
                m = g.run.map
                assert m.gate in g.crates
                m.open_room(m.vault.room)
                assert m.vault.state == "open"

    # A Scout can spend one charge and keep dashing during recharge.
    play()
    player = web.g.players[0]
    player.build.job = "Scout"
    player.build.apply(player)
    web.advance(json.dumps([[[[0, 0, 0, 1, 1]], []]]))
    assert player.dash_charges == 2
    idle = [[[0, 0, 0, 0, 0]], []]
    hud = json.loads(web.advance(json.dumps([idle] * 15)))["players"][0]
    assert 0 < hud["dashRemaining"] < hud["dashDuration"]
    assert 0 < hud["skill"] < hud["skillDuration"]
    assert hud["dash"] == 0
    hud = json.loads(web.advance(json.dumps([idle] * 250)))["players"][0]
    assert hud["dashRemaining"] == hud["skill"] == 0

    play()
    g = web.g
    r = g.run
    for number in range(1, 6):
        assert r.round == number
        g.mode = "Shop"
        forge.begin(r, number)
        web.choose(0, 0)
        assert len(r.blessings) == number
        if number == 2:
            assert r.stage == "Class"
            web.choose(0, 0)
            assert r.job
        if number == 5:
            assert r.stage == "Shop"
        web.choose(0, -1)
        assert g.mode == "Playing"
    saved = web.checkpoint()
    assert play(save=saved)["level"] == 6
    assert web.g.run.job == r.job

    for number in range(5, 31, 5):
        play(10)
        r = web.g.run
        r.round = number - 1
        r.next_round()
        m = r.map
        m.open_room(m.last)
        bosses = [e for e in r.foes if e.boss]
        assert encounters.milestone(number) in {e.kind for e in bosses}
        if number == 10:
            assert len(bosses[0].family) == 2
        m.rooms[m.last].seal_at = 0
        web.g.tick(1/30, {})
        assert r.locked == m.last
        web.paint(compact=True, fast=True)
        web.paint()
        print(number, bosses[0].kind)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as td:
        web.saves.SLOT = Path(td) / "save.json"
        check()
