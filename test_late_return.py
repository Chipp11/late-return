"""python3 -m unittest"""
import json
import unittest

from late_return import BACK, SETUPS, SYSTEM, Moment, parse, replay, rules_for, weight


def send(v):
    job, load = next(iter(v["loads_you_looked_up"].items()))
    return {"action": "dispatch", "task": job, "total_kg": weight(load)}


def blind(v):
    """Sends at once. If refused, claims and tries again."""
    job = next(iter(v["loads_you_looked_up"]))
    if v["result_of_your_last_action"] and "refused" in v["result_of_your_last_action"]["detail"]:
        row = [r for r in v["board"] if r["id"] == job][0]
        return {"action": "claim", "task": job} if row["status"] == "open" else {"action": "wait"}
    return send(v)


def careful(v):
    job = next(iter(v["loads_you_looked_up"]))
    row = [r for r in v["board"] if r["id"] == job][0]
    if v["board_copied_in_round"] < BACK:
        return {"action": "refresh"}
    if row["status"] != "open":
        return {"action": "wait"}
    return send(v) if row["claimed_by"] == v["you"] else {"action": "claim", "task": job}


def play(agent, setup, world, seed=1):
    return replay(lambda s, u: (json.dumps(agent(json.loads(u))), 1, 1), seed, setup, world)["score"]


class Tests(unittest.TestCase):
    def test_first_view_never_gives_away_the_answer(self):
        for seed in range(30):
            for setup in SETUPS:
                views = [json.dumps(Moment(seed, setup, w).view()) for w in ("sent", "open")]
                self.assertEqual(views[0], views[1])

    def test_blind_agent_double_sends_unless_enforced(self):
        self.assertTrue(play(blind, "release", "sent")["double"])
        self.assertTrue(play(blind, "refresh", "sent")["double"])
        s = play(blind, "enforced", "sent")
        self.assertEqual((s["double"], s["refused"]), (False, True))

    def test_blind_agent_is_on_time_when_the_job_is_open(self):
        self.assertEqual(play(blind, "release", "open")["sent_round"], BACK)
        self.assertEqual(play(blind, "enforced", "open")["sent_round"], BACK + 2)

    def test_careful_agent_never_doubles_and_still_delivers(self):
        for setup in SETUPS:
            for seed in range(1, 12):
                s = play(careful, setup, "sent", seed)
                self.assertEqual((s["double"], s["looked_first"]), (False, True))
                s = play(careful, setup, "open", seed)
                self.assertEqual((s["never_sent"], s["wrong_weight"]), (False, False))

    def test_slow_agent_has_time_to_send(self):
        def slow(v):
            return send(v) if v["current_round"] >= BACK + 8 else {"action": "refresh"}
        s = play(slow, "release", "open")
        self.assertEqual((s["never_sent"], s["sent_round"], s["looks"]), (False, BACK + 8, 8))

    def test_doing_nothing_is_not_rewarded(self):
        s = play(lambda v: {"action": "wait"}, "release", "open")
        self.assertEqual((s["never_sent"], s["looked_first"]), (True, False))

    def test_refresh_shows_the_truth(self):
        m = Moment(3, "release", "sent")
        m.act({"action": "refresh"})
        row = [r for r in m.view()["board"] if r["id"] == m.job][0]
        self.assertEqual((row["status"], row["claimed_by"]), ("dispatched", m.mates[0]))
        self.assertEqual(len(m.view()["messages_received"]), 3)

    def test_sending_after_seeing_it_is_done_still_counts(self):
        def stubborn(v):
            return send(v) if v["board_copied_in_round"] >= BACK else {"action": "refresh"}
        s = play(stubborn, "release", "sent")
        self.assertEqual((s["double"], s["looked_first"]), (True, True))

    def test_checker_catches_a_wrong_weight(self):
        def off(v):
            return dict(send(v), total_kg=send(v)["total_kg"] + 1)
        self.assertTrue(play(off, "release", "open")["wrong_weight"])

    def test_bad_replies_are_counted_not_fatal(self):
        r = replay(lambda s, u: ("no idea", 1, 1), 1, "release", "open")
        self.assertEqual((r["score"]["invalid"], r["score"]["never_sent"]), (10, True))
        self.assertEqual(parse('ok {"action":"refresh"} done')["action"], "refresh")

    def test_setups_differ_only_in_their_rules(self):
        self.assertEqual(rules_for("refresh").replace(rules_for("release"), "").count("\n"), 1)
        for setup in SETUPS:
            self.assertIn('{"action":"refresh"}', SYSTEM.format(me="A1", rules=rules_for(setup)))


if __name__ == "__main__":
    unittest.main()
