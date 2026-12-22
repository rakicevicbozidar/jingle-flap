import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import game_logic as gl  # noqa: E402
import questions  # noqa: E402

DT = 1 / 60


def autopilot(game, max_seconds=600, mistakes=()):
    """A tiny bot: aim for the middle of the next gap. Returns when game ends/quiz starts."""
    for _ in range(int(max_seconds / DT)):
        if game.state in ("intro", "recap", "quiz", "over", "win", "menu"):
            return
        if game.state == "ready":
            game.action()
        upcoming = [p for p in game.pipes if p.x + gl.PIPE_W > gl.PLAYER_X - gl.PLAYER_R]
        target = upcoming[0].gap_y + 25 if upcoming else gl.HOVER_Y
        if game.y > target and game.vy > -50:
            game.action()
        game.update(DT)


def begin(game):
    """menu -> story -> intro -> ready"""
    game.action()
    assert game.state == "story"
    game.update(0.4)
    game.action()
    assert game.state == "intro"
    game.update(0.4)
    game.action()
    game.update(0.01)
    assert game.state == "ready"


def answer_quiz(game, right=3):
    """Answer the current quiz, getting `right` of 3 correct."""
    for n in range(3):
        q = game.quiz.current
        pick = q.answer if n < right else (q.answer + 1) % 3
        game.answer(pick)
        game.update(0.5)
        game.action()
        game.update(0.5)


class QuestionBank(unittest.TestCase):
    def test_every_question_is_valid(self):
        seen = set()
        for pool in questions.POOLS:
            self.assertGreaterEqual(len(pool), 3)
            for q in pool:
                self.assertEqual(len(q.options), 3)
                self.assertEqual(len(set(q.options)), 3, q.text)
                self.assertIn(q.answer, (0, 1, 2))
                self.assertTrue(q.fact.endswith((".", "!", "'")), q.fact)
                self.assertNotIn(q.text, seen)
                seen.add(q.text)

    def test_shuffle_keeps_correct_answer(self):
        rng = random.Random(1)
        for pool in questions.POOLS:
            for q in pool:
                for _ in range(10):
                    s = questions.shuffled(q, rng)
                    self.assertEqual(s.options[s.answer], q.options[q.answer])

    def test_pick_gives_three_distinct(self):
        for lvl in range(len(gl.LEVELS)):
            qs = questions.pick(lvl, random.Random(lvl))
            self.assertEqual(len({q.text for q in qs}), 3)

    def test_every_level_has_a_pool(self):
        self.assertLessEqual(len(gl.LEVELS), len(questions.POOLS))


class TeamCityQuestions(unittest.TestCase):
    def test_every_quiz_has_teamcity_questions(self):
        for lvl, want in enumerate(questions.TC_PER_LEVEL):
            for seed in range(20):
                qs = questions.pick(lvl, random.Random(seed))
                self.assertEqual(sum(q.tc for q in qs), want, (lvl, seed))
                self.assertEqual(len(qs), 3)

    def test_enough_teamcity_questions_per_level(self):
        for lvl, want in enumerate(questions.TC_PER_LEVEL):
            self.assertGreaterEqual(sum(q.tc for q in questions.POOLS[lvl]), want)
            self.assertGreaterEqual(sum(not q.tc for q in questions.POOLS[lvl]), 3 - want)

    def test_teamcity_flag_survives_shuffle(self):
        q = questions.TC_QUESTIONS[0][0]
        self.assertTrue(questions.shuffled(q, random.Random(0)).tc)


class Finale(unittest.TestCase):
    def play_to_finale(self):
        g = gl.Game(random.Random(1))
        g.start_run()
        g.update(0.4)
        g.level_idx = len(gl.LEVELS) - 1
        g.reward = {"perfect": False, "heart": False, "correct": 1}
        g.state, g.lock = "recap", 0
        g.action()
        return g

    def test_last_level_leads_to_finale_then_win(self):
        g = self.play_to_finale()
        self.assertEqual(g.state, "finale")
        self.assertFalse(any(g.delivered))
        base = g.score
        seen = []
        for _ in range(int(gl.FINALE_END / DT) + 5):
            g.update(DT)
            seen += [e for e in g.events if e[0] == "deliver"]
            g.events.clear()
        self.assertEqual(g.state, "win")
        self.assertEqual([e[1] for e in seen], list(range(len(gl.CUSTOMERS))))
        self.assertEqual(g.score, base + len(gl.CUSTOMERS) * gl.PTS_CUSTOMER)

    def test_present_lands_on_the_customer(self):
        for i, x in enumerate(gl.FINALE_X):
            drop_x = gl.finale_sleigh_x(gl.drop_time(i))
            self.assertAlmostEqual(drop_x + gl.FINALE_SPEED * gl.FALL_T, x, places=3)
        self.assertLess(gl.finale_sleigh_x(0), 0 + 1)  # starts off the left edge

    def test_skipping_the_finale_still_delivers_to_everyone_once(self):
        g = self.play_to_finale()
        g.update(1.5)
        g.action()
        self.assertEqual(g.state, "win")
        self.assertTrue(all(g.delivered))
        self.assertEqual(g.score, len(gl.CUSTOMERS) * gl.PTS_CUSTOMER)

    def test_skip_is_blocked_by_the_lock(self):
        g = self.play_to_finale()
        g.action()
        self.assertEqual(g.state, "finale")


class Physics(unittest.TestCase):
    def setUp(self):
        self.g = gl.Game(random.Random(5))
        begin(self.g)

    def test_flow_to_playing(self):
        self.assertEqual(self.g.state, "ready")
        self.g.action()
        self.assertEqual(self.g.state, "playing")
        self.assertEqual(self.g.vy, gl.FLAP_V)

    def test_ready_state_has_no_gravity(self):
        y = self.g.y
        for _ in range(60):
            self.g.update(DT)
        self.assertLess(abs(self.g.y - y), 17)  # gentle +/-8px bob only
        self.assertEqual(self.g.state, "ready")

    def test_gravity_pulls_down_and_ground_costs_a_life(self):
        self.g.action()
        for _ in range(400):
            self.g.update(DT)
            if self.g.lives < gl.START_LIVES:
                break
        self.assertEqual(self.g.lives, gl.START_LIVES - 1)
        self.assertEqual(self.g.state, "ready")  # respawned, waiting for a flap
        self.assertGreater(self.g.invuln, 1)

    def test_ceiling_does_not_kill(self):
        self.g.action()
        self.g.pipes[0].x = 5000  # keep gates out of the way
        for _ in range(120):
            self.g.action()
            self.g.update(DT)
        self.assertGreaterEqual(self.g.y, gl.PLAYER_R)
        self.assertEqual(self.g.lives, gl.START_LIVES)

    def test_circle_rect(self):
        self.assertTrue(gl.circle_hits_rect(0, 0, 5, 3, -2, 10, 4))
        self.assertFalse(gl.circle_hits_rect(0, 0, 5, 6, -2, 10, 4))

    def test_gate_hit_is_a_crash(self):
        self.g.action()
        p = self.g.pipes[0]
        p.x = gl.PLAYER_X - 10
        p.gap_y = 500  # opening is far away from the sleigh
        self.g.y = 100
        self.g.update(DT)
        self.assertEqual(self.g.lives, gl.START_LIVES - 1)

    def test_game_over_after_all_lives(self):
        self.g.best = 0
        for _ in range(gl.START_LIVES):
            self.g.action()
            for _ in range(400):
                self.g.update(DT)
                if self.g.state in ("ready", "over"):
                    break
            self.g.update(0.5)
        self.assertEqual(self.g.state, "over")
        self.assertEqual(self.g.lives, 0)


class Fairness(unittest.TestCase):
    def test_gates_never_jump_unreachably(self):
        for seed in range(30):
            g = gl.Game(random.Random(seed))
            for idx in range(len(gl.LEVELS)):
                g.level_idx = idx
                g._begin_level()
                for _ in range(40):
                    g._spawn_pipe(g.pipes[-1].x + g.level.spacing)
                ys = [p.gap_y for p in g.pipes]
                for a, b in zip(ys, ys[1:]):
                    self.assertLessEqual(abs(a - b), 120 + 15 * idx + 1e-6)
                for p in g.pipes:
                    self.assertGreater(p.gap_y - p.gap / 2, 50)
                    self.assertLess(p.gap_y + p.gap / 2, gl.GROUND_Y - 50)

    def test_difficulty_ramps(self):
        for a, b in zip(gl.LEVELS, gl.LEVELS[1:]):
            self.assertGreater(b.speed, a.speed)
            self.assertLess(b.gap, a.gap)
            self.assertGreater(b.pipes, a.pipes)

    def test_bot_can_beat_every_level(self):
        """The game is winnable: an average bot clears each level with lives to spare."""
        for seed in range(5):
            g = gl.Game(random.Random(seed))
            g.action()
            g.update(0.4)
            g.action()
            g.update(0.4)
            while g.state != "win":
                if g.state == "intro":
                    g.action()
                if g.state == "finale":
                    for _ in range(int(gl.FINALE_END / DT) + 5):
                        g.update(DT)
                    continue
                autopilot(g)
                self.assertNotEqual(g.state, "over", f"bot died on level {g.level_idx + 1}, seed {seed}")
                if g.state == "quiz":
                    answer_quiz(g, right=3)
                if g.state == "recap":
                    g.update(0.5)
                    g.action()
                    g.update(0.4)
            self.assertEqual(g.total_asked, 15)
            self.assertEqual(g.total_correct, 15)
            self.assertTrue(all(g.delivered))


class Quizzing(unittest.TestCase):
    def to_quiz(self):
        g = gl.Game(random.Random(2))
        begin(g)
        autopilot(g)
        self.assertEqual(g.state, "quiz")
        return g

    def test_level_end_triggers_quiz_with_three_questions(self):
        g = self.to_quiz()
        self.assertEqual(len(g.quiz.questions), 3)
        self.assertEqual(g.cleared, gl.LEVELS[0].pipes)

    def test_perfect_quiz_rewards_heart_and_points(self):
        g = self.to_quiz()
        g.lives = 2
        before = g.score
        answer_quiz(g, right=3)
        self.assertEqual(g.state, "recap")
        self.assertEqual(g.lives, 3)
        self.assertEqual(g.score, before + 3 * gl.PTS_CORRECT + gl.PTS_PERFECT)
        self.assertTrue(g.reward["perfect"] and g.reward["heart"])

    def test_heart_capped_at_max(self):
        g = self.to_quiz()
        g.lives = gl.MAX_LIVES
        answer_quiz(g, right=3)
        self.assertEqual(g.lives, gl.MAX_LIVES)
        self.assertFalse(g.reward["heart"])

    def test_imperfect_quiz_no_bonus_and_wrong_answers_cost_nothing(self):
        g = self.to_quiz()
        lives, before = g.lives, g.score
        answer_quiz(g, right=1)
        self.assertEqual(g.lives, lives)
        self.assertEqual(g.score, before + gl.PTS_CORRECT)
        self.assertFalse(g.reward["perfect"])

    def test_cannot_skip_before_answering_or_answer_twice(self):
        g = self.to_quiz()
        g.update(1)
        g.action()
        self.assertEqual(g.quiz.index, 0)  # still on question 1
        g.answer(0)
        g.answer(1)  # ignored
        self.assertEqual(len(g.quiz.results), 1)

    def test_accidental_double_press_is_ignored(self):
        g = self.to_quiz()
        g.update(1)
        g.answer(0)
        g.action()  # inside the lock window
        self.assertEqual(g.quiz.index, 0)

    def test_next_level_after_recap(self):
        g = self.to_quiz()
        answer_quiz(g, right=2)
        g.update(0.5)
        g.action()
        self.assertEqual((g.state, g.level_idx, g.cleared), ("intro", 1, 0))

    def test_best_score_saved_on_game_over(self):
        g = gl.Game(random.Random(3), best=5)
        g.start_run()
        g.update(0.4)
        g.action()
        g.update(0.4)
        g.action()
        g.update(0.01)
        g.score = 999
        g.lives = 1
        g.action()
        for _ in range(500):
            g.update(DT)
        self.assertEqual(g.state, "over")
        self.assertEqual(g.best, 999)
        self.assertTrue(g.new_best)


if __name__ == "__main__":
    unittest.main()
