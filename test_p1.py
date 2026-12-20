import unittest
from unittest.mock import patch
from time import sleep, monotonic

from student import strategy as st, scorer, prompts, vectors
from student.clue_rules import validate_clue


def board(ours=("ЯБЛОКО", "ГРУША"), black="ЯД"):
    return dict(ours=list(ours), opponents=[], neutral=[], assassin=[black],
                all=[*ours, black])


class Regression(unittest.TestCase):
    def test_index(self):
        for cards in (["ЛЁД", "ВОЛНА"], ["ЛЕД"], ["ШОВ"], [], ["НЕИЗВЕСТНО"]):
            expected = [vectors.DISPLAY[w] for w in vectors.MODEL if vectors.closest_match(w, cards)]
            self.assertEqual(vectors.Profiles(board(cards)).related(), expected)
        self.assertEqual(vectors.closest_match("лед", ["МОРОЗ"]), 1)
        self.assertEqual(vectors.train("лёд лед лёд снег")["лед"]["снег"], 1)

    def test_judge(self):
        for bad in ("-3", "99", "7/10", "nan", "10.1", "9 баллов"):
            self.assertFalse(scorer._parse_judge_response(f"фрукт | {bad} | ГРУША", ["ГРУША"]))
        for bad in ("", "фрукт | 8 |", "фрукт | 0 | ГРУША", "фрукт | 9 | ЯД",
                    "фрукт | 9 | ГРУША\nфрукт | 10 | ГРУША"):
            self.assertIsNone(scorer.pick_best_clue([("фрукт", ["ГРУША"])], board(), ask=lambda _: bad))

    def test_black_veto(self):
        b = board(["ВОЛНА"], "БЕРЕГ")
        items = [(w, b["ours"]) for w in ("море", "океан")]
        self.assertIsNone(scorer.pick_best_clue(items, b, ask=lambda _: self.fail()))

    def test_parser(self):
        self.assertEqual(prompts._parse_response("морской берег: ЛЕД\n1. мороз: ЛЕД", ["ЛЁД"]),
                         [("мороз", ["ЛЁД"])])

    def test_six(self):
        items = [(w, ["ГРУША"]) for w in "машина часы ручка море парус ворота".split()]
        items.append(("фрукт", board()["ours"]))
        pool = scorer.shortlist(items, board(), vectors.Profiles(board()), set())
        self.assertIn("фрукт", dict(pool))
        self.assertLessEqual(len(pool), 6)

    def test_hybrid(self):
        with patch.object(st.llm, "ask", side_effect=["", "фрукт | 9 | ГРУША, ЯБЛОКО"]), \
                patch.object(st, "_fallback_clue", side_effect=AssertionError):
            self.assertEqual(st.get_clue(board()), "фрукт 2")

    def test_unknown(self):
        b = board(black="КВАЗИКРИСТАЛЛ")
        for answer in ("ДА", "", "может быть"):
            replies = iter(["фрукт | 9 | ГРУША", answer])
            self.assertIsNone(scorer.pick_best_clue([("фрукт", ["ГРУША"])], b, ask=lambda _: next(replies)))
        with self.assertRaises(ValueError):
            st._fallback_clue(b)

    def test_reserve_once(self):
        with patch.object(st.llm, "ask", side_effect=TimeoutError), \
                patch.object(st, "_fallback_clue", side_effect=ValueError) as fallback:
            with self.assertRaises(ValueError):
                st.get_clue(board())
            fallback.assert_called_once()

    def test_deadline(self):
        with patch.object(st, "MAX_TIME_SEC", .35), \
                patch.object(st.llm, "ask", side_effect=lambda *a, **kw: sleep(1)):
            t = monotonic()
            validate_clue(st.get_clue(board()), board())
            self.assertLess(monotonic()-t, .8)

    def test_rejected(self):
        turn = st.Turn(board())
        first = st._fallback_clue(board(), turn)
        turn.rejected.add(vectors.norm(first.split()[0]))
        self.assertNotEqual(st._fallback_clue(board(), turn), first)

    def test_second_target_when_unknown(self):
        replies = iter(["фрукт | 9 | ГРУША\nсад | 8 | ЯБЛОКО", "ДА", "НЕТ"])
        items = [("фрукт", ["ГРУША"]), ("сад", ["ЯБЛОКО"])]
        self.assertEqual(scorer.pick_best_clue(items, board(black="КВАЗИКРИСТАЛЛ"),
                                              ask=lambda _: next(replies)), "сад 1")

    def test_opened_and_noun(self):
        b = board()
        b["all"].append("ФРУКТ")
        turn = st.Turn(b)
        self.assertFalse(turn.allowed("фрукт"))
        self.assertFalse(turn.allowed("зелёный"))

    def test_chess(self):
        b = board(["ШАХМАТЫ", "КОРОЛЕВА"], "ПЕШКА")
        turn = st.Turn(b)
        self.assertFalse(turn.allowed("фигура"))
        self.assertNotEqual(st._fallback_clue(b, turn), "фигура 1")

    def test_zero_not_revived(self):
        with patch.object(st.llm, "ask", side_effect=["", "фрукт | 0 | ГРУША"]):
            self.assertNotEqual(st.get_clue(board()), "фрукт 1")

    def test_empty(self):
        with patch.object(st.llm, "ask") as ask:
            with self.assertRaises(ValueError):
                st.get_clue(board([]))
            ask.assert_not_called()

    def test_retry(self):
        b = board(["КВАЗИКРИСТАЛЛ"])
        with patch.object(st.llm, "ask", side_effect=["", "минерал: КВАЗИКРИСТАЛЛ",
                                                    "минерал | 8 | КВАЗИКРИСТАЛЛ"]) as ask:
            self.assertEqual(st.get_clue(b), "минерал 1")
            self.assertEqual(ask.call_count, 3)


if __name__ == "__main__":
    unittest.main()
