"""The grind tracker: EXP/hr, time to level and a per-map log, from the HUD's EXP."""
import pytest

import grind

NEED = 122755          # EXP for level 32 (73,665 at 60.01%)


def pct(exp, need=NEED):
    return round(exp / need * 100, 2)


def tracker(tmp_path):
    return grind.Grind(tmp_path / "grind.sqlite")


def feed(g, exps, t0=0.0, step=6.0, level=32, map_id=1, name="Ant Tunnel I"):
    t = t0
    for e in exps:
        for _ in range(3):             # the app reads every 1.5-2 s; two reads agree before a change counts
            g.update(e, pct(e), level, map_id, name, t)
            t += step / 3
    return t


def test_ten_minutes_at_steady_pace(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(101)])     # +100 EXP every 6 s for 10 minutes
    s = g.summary(t)
    assert abs(s["exp_hr"] - 60000) / 60000 < 0.02
    assert abs(s["exp_hr_5m"] - 60000) / 60000 < 0.02
    assert s["ttl_s"] is not None and abs(s["ttl_s"] - (NEED - 60000) / 60000 * 3600) < 60


def test_time_to_level_waits_for_a_minute(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(8)])        # 42 seconds
    assert g.summary(t)["ttl_s"] is None


def test_fifteen_idle_seconds_pause(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(11)])       # a minute of grinding
    active = g.summary(t)["active_s"]
    t = feed(g, [51000] * 20, t0=t)                         # two minutes in town: no gains
    assert g.summary(t)["running"] is False
    assert g.summary(t)["active_s"] - active <= 16


def test_map_change_starts_a_new_segment_in_the_log(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(30)])
    t = feed(g, [53000 + 100 * i for i in range(30)], t0=t, map_id=2, name="Ant Tunnel II")
    g.flush(t)
    rows = g.history(10)
    assert [r["map_id"] for r in rows] == [2, 1]
    assert all(r["exp_gained"] > 0 for r in rows)
    assert g.summary(t)["map"] == "Ant Tunnel II"


def test_level_up_keeps_counting(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [122000, 122000])
    before = g.summary(t)["gained"]
    for _ in range(4):
        g.update(500, 0.2, 33, 1, "Ant Tunnel I", t)
        t += 2
    # the level's EXP is worked out from the HUD's two-decimal percent: right to about a thousandth
    assert abs(g.summary(t)["gained"] - before - ((NEED - 122000) + 500)) <= NEED * 0.001


def test_a_level_shown_before_its_exp_adds_no_extra_level(tmp_path):
    """Live, 2026-11-08: the level went 33 -> 34 a few reads before the HUD's EXP did, and the old
    level's EXP read as the new one's added a whole level (a KPQ run logged at 161,522 EXP)."""
    g = tracker(tmp_path)
    t = feed(g, [121000, 122000])
    before = g.summary(t)["gained"]
    for _ in range(4):
        g.update(122000, pct(122000), 33, 1, "Ant Tunnel I", t)    # the new level, the old EXP
        t += 2
    for _ in range(4):
        g.update(500, 0.2, 33, 1, "Ant Tunnel I", t)
        t += 2
    assert abs(g.summary(t)["gained"] - before - ((NEED - 122000) + 500)) <= NEED * 0.001


def test_the_five_minute_rate_is_over_five_minutes_of_grinding(tmp_path):
    """Live, 2026-11-08: 4 idle minutes, then one minute of 5,524 EXP showed 931K EXP/hr and
    level 35 in 8 minutes. The rate is the EXP of the last 5 minutes of grinding, over those."""
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(51)])        # 5 minutes at 60K/hr
    t = feed(g, [55000] * 40, t0=t)                           # 4 minutes idle
    t = feed(g, [55000, 60500], t0=t)                         # one big lump (a quest turned in)
    s = g.summary(t)
    assert s["gained"] == 10500                               # the lump is in the total...
    assert abs(s["exp_hr_5m"] - 60000) / 60000 < 0.05         # ...not in the killing pace
    assert abs(s["exp_hr"] - 60000) / 60000 < 0.05
    # time to level goes by the clock: 10,500 EXP over the session's ~9.5 minutes, idle included
    clock = 10500 / (t - 0.0) * 3600
    assert abs(s["exp_hr_clock"] - clock) / clock < 0.05
    assert abs(s["ttl_s"] - (NEED - 60500) / clock * 3600) < 120


def test_low_level_kills_are_not_lumps(tmp_path):
    """At a low level one kill is over 1% of the level. Only the first gain after a break may be
    a lump: the kills that follow it are killing pace, and the clock runs."""
    g = tracker(tmp_path)
    need = 4000
    t = 0.0
    for i in range(60):                                       # +50 EXP (1.25% of the level) every 6 s
        e = 200 + 50 * i
        for _ in range(3):
            g.update(e, pct(e, need), 10, 1, "Snail Park", t)
            t += 2.0
    s = g.summary(t)
    assert s["active_s"] > 300
    assert abs(s["exp_hr"] - 30000) / 30000 < 0.05           # 50 EXP every 6 s
    assert abs(s["exp_hr_5m"] - 30000) / 30000 < 0.05


def test_exp_hr_counts_waits_but_not_breaks(tmp_path):
    """Live, 2026-11-11 (Ant Tunnel I): counting only 15 s after each gain showed ~100K/hr against
    ~66K really made. EXP/hr is the session's EXP over its grinding time: waits up to a minute
    (respawns, walking) count, a longer break doesn't."""
    g = tracker(tmp_path)
    exps, e = [], 50000
    for _ in range(5):
        for _ in range(10):                                   # 10 kills, +100 EXP every 6 s
            e += 100
            exps.append(e)
        exps += [e] * 5                                       # a 36 s wait for the respawn
    exps += [e] * 30                                          # a 3-minute break
    for _ in range(10):
        e += 100
        exps.append(e)
    t = feed(g, [50000] + exps)
    s = g.summary(t)
    # the gaps between the 60 kills: 9 x 6 s in each of the 6 runs of kills, and 4 waits of 36 s;
    # the 5th wait runs into the break (216 s since the last kill), so none of it counts
    grinding = 6 * 9 * 6 + 4 * 36
    assert s["gained"] == 6000
    assert abs(s["active_s"] - grinding) < 7                  # + the open gap since the last kill
    assert abs(s["exp_hr"] - 6000 / grinding * 3600) / (6000 / grinding * 3600) < 0.03


def test_paused_time_is_not_grinding_time(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(11)])         # 10 kills in a minute
    active = g.summary(t)["active_s"]
    g.pause(True)
    t = feed(g, [51000] * 5, t0=t)                            # 30 s paused
    g.pause(False)
    t = feed(g, [51100], t0=t)
    assert abs(g.summary(t)["active_s"] - active) < 7


def test_time_to_level_by_the_clock_counts_idle_minutes(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(51)])        # 5 minutes at 60K/hr
    t = feed(g, [55000] * 50, t0=t)                           # 5 minutes looting and chatting
    s = g.summary(t)
    assert abs(s["exp_hr"] - 60000) / 60000 < 0.05            # killing pace
    assert abs(s["exp_hr_clock"] - 30000) / 30000 < 0.05      # half the time killing
    assert abs(s["ttl_s"] - (NEED - 55000) / 30000 * 3600) < 120


def test_a_lone_lower_read_is_ignored(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [60000, 60100])
    g.update(6010, pct(6010), 32, 1, "Ant Tunnel I", t)      # a digit dropped, once
    t = feed(g, [60200], t0=t + 3)
    assert g.summary(t)["gained"] == 200


def test_exp_going_down_twice_without_level_up_is_still_dropped(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [60000, 60100, 30000, 30000])
    assert g.summary(t)["gained"] == 100


def test_real_exp_per_map_from_the_log(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(101)])
    g.flush(t)
    assert abs(tracker(tmp_path).by_map()[1] - 60000) / 60000 < 0.02


def test_mesos_per_hour(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(21)])
    g.mesos(100000, 1.0)
    g.mesos(110000, t)
    assert abs(g.summary(t)["mesos_hr"] - 10000 / g.summary(t)["active_s"] * 3600) < 1


def test_reset_starts_over(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(11)])
    g.reset(t)
    assert g.summary(t)["gained"] == 0


def test_a_percent_that_disagrees_with_the_exp_is_a_misread(tmp_path):
    """Live, 2026-11-07: 29,977 [21.62%] read as 29,877 [21.62%] twice; and 30,420 [21.94%] as 21.34."""
    g = tracker(tmp_path)
    t = feed(g, [29500, 29600])
    before = g.summary(t)["gained"]
    for _ in range(3):
        g.update(29877, 21.62, 32, 1, "Ant Tunnel I", t)
        t += 2
    for _ in range(3):
        g.update(30420, 21.34, 32, 1, "Ant Tunnel I", t)
        t += 2
    assert g.summary(t)["gained"] == before
    t = feed(g, [30447], t0=t)
    assert g.summary(t)["gained"] == before + 847


def test_the_levels_exp_needs_three_reads_that_agree(tmp_path):
    g = tracker(tmp_path)
    g.update(50000, pct(50000), 32, 1, "Ant Tunnel I", 0)
    g.update(50000, pct(50000), 32, 1, "Ant Tunnel I", 2)
    assert g.need is None
    g.update(50000, pct(50000), 32, 1, "Ant Tunnel I", 4)
    assert abs(g.need - NEED) < NEED * 0.001


def test_a_level_exp_set_by_misreads_is_replaced(tmp_path):
    """Live, 2026-11-07: right after a start, "96 [22.5%]" read three times set the level's EXP to 427."""
    g = tracker(tmp_path)
    for i in range(3):
        g.update(96, 22.5, 32, 1, "Ant Tunnel I", i * 2)
    t = feed(g, [50000 + 100 * i for i in range(6)], t0=10)
    assert abs(g.need - NEED) < NEED * 0.001
    before = g.summary(t)["gained"]
    assert before < 600                       # nothing counted from 96 up to 50,000
    t = feed(g, [50600, 50700], t0=t)
    assert g.summary(t)["gained"] == before + 200


def test_one_misread_held_while_you_stand_still_drops_nothing(tmp_path):
    """Live, 2026-11-08: standing still between kills, one misread EXP read the same a dozen times
    'agreed' on another level EXP, replaced the right one and dropped 1,353 EXP across the gap."""
    g = tracker(tmp_path)
    t = feed(g, [60000, 60100])
    before = g.summary(t)["gained"]
    for _ in range(12):
        g.update(66100, pct(60100), 32, 1, "Ant Tunnel I", t)   # a 0 read as 6, the same every time
        t += 2
    assert abs(g.need - NEED) < NEED * 0.001
    t = feed(g, [60500], t0=t)
    assert g.summary(t)["gained"] == before + 400


def test_a_misread_level_doesnt_stop_counting(tmp_path):
    g = tracker(tmp_path)
    for i in range(3):
        g.update(96, 22.5, 23, 1, "Ant Tunnel I", i * 2)      # the HUD's level misread too
    t = feed(g, [50000 + 100 * i for i in range(4)], t0=10)
    assert g.summary(t)["gained"] > 0


def test_summary_feeds_the_card(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(21)], t0=6000.0)     # two minutes, +100 every 6 s
    s = g.summary(t)
    assert s["level"] == 32 and abs(s["need"] - NEED) < NEED * 0.001
    assert s["left"] == s["need"] - 52000
    assert len(s["spark"]) == grind.SPARK_MINUTES and sum(s["spark"]) == s["gained"] == 2000
    assert s["since"] is not None and s["since"] >= 6000.0


# ---- party quests: a run from entering to leaving, its stages one run

KPQ = [(80000000 + 100 * i, f"1st Accompaniment <{s}>") for i, s in
       enumerate(["1st Stage", "2nd Stage", "3rd Stage", "4th stage", "Last Stage", "Bonus"])]


def kpq_run(g, t, exp0, gains=(800, 0, 1200, 1500, 2000, 0)):
    """One Kerning PQ run: Kerning City, then each stage with a quiet minute and a lump of EXP."""
    t = feed(g, [exp0] * 3, t0=t, map_id=103000000, name="Kerning City")
    e = exp0
    for (mid, name), gain in zip(KPQ, gains):
        t = feed(g, [e] * 10, t0=t, map_id=mid, name=name)          # a minute on the stage
        e += gain
        t = feed(g, [e] * 2, t0=t, map_id=mid, name=name)
    t = feed(g, [e] * 3, t0=t, map_id=103000000, name="Kerning City")
    return t, e


def test_pq_of_names_kerning_pq_by_its_maps():
    assert grind.pq_of("1st Accompaniment <2nd Stage>") == "Kerning PQ"
    assert grind.pq_of("1st Accompaniment <Exit>") == "Kerning PQ"
    assert grind.pq_of("Kerning City") is None
    assert grind.pq_of(None) is None


@pytest.mark.parametrize("text", ["1st Accornpanijnent", "1 st Accompaniment", "1st Accompanirnent <4tIi stage>"])
def test_pq_of_read_knows_kpq_from_a_title_cut_short(text):
    assert grind.pq_of_read(text) == "Kerning PQ"


@pytest.mark.parametrize("text", [None, "", "Kerning City", "Ant Tunnel I", "1st"])
def test_pq_of_read_leaves_other_titles(text):
    assert grind.pq_of_read(text) is None


@pytest.mark.parametrize("name", ["Down and Down", "Deep Burrow", "Crossroads of Corruption", "The Tricolor Halls",
                                  "The Dimlit Path", "The Abandoned House", "Zelya\u2019s Home", "Zelya's Home",
                                  "Road\u2019s End", "The Hidden Hollow", "deep burrow"])
def test_pq_of_names_the_road_home_by_its_maps(name):
    assert grind.pq_of(name) == "The Road Home PQ"


@pytest.mark.parametrize("name", ["The Faded Threshold", "Forgotten Hollow", "Rotten House", "Deep Burrow II"])
def test_pq_of_leaves_maps_near_the_road_home(name):
    assert grind.pq_of(name) is None


def test_pq_of_knows_each_pq_by_its_own_name():
    """The tracker's map when the stage is unknown is the PQ's name: it must still be that PQ."""
    for pq, _ in grind.PQS:
        assert grind.pq_of(grind.pq_place(pq)) == pq


@pytest.mark.parametrize("text", ["Deep Burr0w", "The Tricolor Ha1ls", "Zelya's Hom", "The Abandoncd House",
                                  "Crossroads of Corruptlon"])
def test_pq_of_read_knows_the_road_home_from_a_poor_read(text):
    assert grind.pq_of_read(text) == "The Road Home PQ"


@pytest.mark.parametrize("text", ["Forgotten Hollow", "Rotten House", "The Faded Threshold", "Another Path",
                                  "Henesys Town Hall", "Deep"])
def test_pq_of_read_leaves_titles_near_the_road_home(text):
    assert grind.pq_of_read(text) is None


def test_a_kpq_run_is_one_row_with_its_whole_time(tmp_path):
    g = tracker(tmp_path)
    t, _ = kpq_run(g, 0.0, 50000)
    g.flush(t)
    rows = g.history(10)
    assert len(rows) == 1                               # the stages don't split it
    r = rows[0]
    assert r["map"] == "Kerning PQ" and r["pq"] == "Kerning PQ" and r["map_id"] is None
    assert r["exp_gained"] == 5500
    assert r["active_s"] > 6 * 60                       # the quiet minutes count: a run is wall time


def test_pq_summary_counts_runs_today(tmp_path):
    g = tracker(tmp_path)
    t, e = kpq_run(g, 0.0, 50000)
    t, e = kpq_run(g, t, e)
    t = feed(g, [e] * 3, t0=t, map_id=KPQ[0][0], name=KPQ[0][1])   # the third run has just begun
    s = g.summary(t)
    assert s["map"] == "Kerning PQ"
    pq = s["pq"]
    assert pq["name"] == "Kerning PQ" and pq["stage"] == "1st Accompaniment <1st Stage>"
    assert pq["runs"] == 2 and pq["avg_exp"] == 5500
    assert abs(pq["exp_hr"] - 11000 / (pq["secs"] / 3600)) < 1
    assert pq["run_exp"] == 0 and pq["run_secs"] >= 0
    assert pq["runs_to_level"] == -(-(NEED - e) // 5500)


def test_out_of_the_pq_the_card_has_no_run(tmp_path):
    g = tracker(tmp_path)
    t, e = kpq_run(g, 0.0, 50000)
    t = feed(g, [e + 100 * i for i in range(20)], t0=t, map_id=1, name="Ant Tunnel I")
    s = g.summary(t)
    assert s["pq"] is None and s["map"] == "Ant Tunnel I"


def test_by_map_leaves_pq_runs_out(tmp_path):
    g = tracker(tmp_path)
    t, _ = kpq_run(g, 0.0, 50000)
    g.flush(t)
    assert g.by_map(min_active=0) == {}


def add(g, map_id, map, lv, exp, secs, pq=None):
    g.db.execute("INSERT INTO sessions (start, end, map_id, map, level_start, level_end, exp_gained, active_s, pq)"
                 " VALUES (0, ?, ?, ?, ?, ?, ?, ?, ?)", (secs, map_id, map, lv[0], lv[1], exp, secs, pq))
    g.db.commit()


def test_best_maps_last_five_levels(tmp_path):
    g = tracker(tmp_path)
    add(g, map_id=1, map="Ant Tunnel I", lv=(32, 33), exp=612_000, secs=3600)
    add(g, map_id=2, map="Ant Tunnel II", lv=(31, 32), exp=287_000, secs=1800)
    add(g, map_id=3, map="Pig Beach", lv=(20, 21), exp=900_000, secs=3600)      # too long ago
    add(g, map_id=4, map="Short Stop", lv=(33, 33), exp=99_000, secs=300)       # under 10 minutes
    add(g, map_id=5, map="1st Stage", lv=(33, 33), exp=999_000, secs=3600, pq="Kerning PQ")   # a party quest
    best = g.best_maps(33)
    assert [b["map"] for b in best] == ["Ant Tunnel I", "Ant Tunnel II"]
    assert best[0]["exp_hr"] == 612_000 and (best[0]["level_lo"], best[0]["level_hi"]) == (32, 33)


def test_best_maps_empty_log(tmp_path):
    assert tracker(tmp_path).best_maps(33) == []


# ---- EXP that couldn't be read for a while (live 2026-11-26: the game switched to 2560 x 1440, the
# HUD's EXP went unread for minutes while the party kept killing; the gain that came in when it read
# again counted, its minutes didn't: 200,884/hr shown against ~124K by the clock)

def unread_for(g, t, seconds, every=1.5):
    end = t + seconds
    while t < end:
        g.unread(t)
        t += every
    return t


def test_a_gain_across_minutes_of_unread_exp_doesnt_inflate_the_rate(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(51)])          # 5 minutes at 60,000/hr
    t = unread_for(g, t, 180)                                   # 3 minutes the EXP can't be read...
    t = feed(g, [50000 + 100 * 50 + 3000 + 100 * i for i in range(51)], t0=t)   # ...+3,000 meanwhile, then on
    s = g.summary(t)
    assert abs(s["exp_hr"] - 60000) / 60000 < 0.03, s["exp_hr"]
    assert s["gained"] == 100 * 50 + 3000 + 100 * 50            # every gain is still counted as gained


def test_a_short_unread_spell_is_just_grinding(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(51)])
    t = unread_for(g, t, 20)                                    # 20 s unread: under a break, still grinding
    t = feed(g, [50000 + 100 * 50 + 300 + 100 * i for i in range(51)], t0=t)
    s = g.summary(t)
    assert abs(s["exp_hr"] - 60000) / 60000 < 0.05, s["exp_hr"]


def test_a_real_break_with_the_exp_read_is_still_a_break(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(51)])
    t = feed(g, [55000] * 30, t0=t)                             # 3 minutes standing still, EXP read
    t = feed(g, [55000 + 100 * i for i in range(1, 51)], t0=t)
    assert abs(g.summary(t)["exp_hr"] - 60000) / 60000 < 0.03


def test_exp_read_only_now_and_then_doesnt_inflate_the_rate(tmp_path):
    # the live pattern: a good read every minute or so, each a kill's worth up (under LUMP_SHARE),
    # every wait between them over BREAK; before, each gain counted and none of the minutes did
    g = tracker(tmp_path)
    t = feed(g, [50000 + 100 * i for i in range(51)])          # 5 minutes at 60,000/hr
    e = 55000
    for _ in range(4):
        t = unread_for(g, t, 75)
        e += 1000                                               # what 75 s of 60,000/hr would make: 1,250
        t = feed(g, [e], t0=t)
    t = feed(g, [e + 100 * i for i in range(1, 51)], t0=t)
    s = g.summary(t)
    assert abs(s["exp_hr"] - 60000) / 60000 < 0.03, s["exp_hr"]


def test_exp_rising_on_every_read_is_counted_as_it_rises(tmp_path):
    # live 2026-11-27, six in a party: the EXP up on every read, so no two agreed and the session
    # showed 0 gained for a minute of 1,844 EXP, then a chunk all at once
    g = tracker(tmp_path)
    t = feed(g, [50000])
    e = 50000
    for _ in range(30):
        e += 37
        g.update(e, pct(e), 32, 1, "Ant Tunnel I", t)
        t += 2.0
    s = g.summary(t)
    assert s["gained"] >= 37 * 28 and s["running"] is True


def test_a_misread_spike_while_rising_isnt_counted(tmp_path):
    g = tracker(tmp_path)
    t = feed(g, [50000])
    for e in (50037, 58037, 50111, 50148, 50185):         # 58037: one digit misread
        g.update(e, pct(e), 32, 1, "Ant Tunnel I", t)
        t += 2.0
    assert g.summary(t)["gained"] <= 185
