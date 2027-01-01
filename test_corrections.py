import contextlib
import io
import unittest

from corrections import CORRECTIONS, apply_corrections, misfiled_ids, misfiled_years, period_problem


def race(period, **extra):
    return {"year": "2027", "month": 3, "day": 21, "event_id": "1", "event_name": "대회",
            "registration_period": period, **extra}


def run(event):
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        apply_corrections([event])
    return log.getvalue()


class PeriodTest(unittest.TestCase):
    def test_normal_periods_are_untouched(self):
        for period in ("2026년12월4일~2027년3월20일", "2026년12월4일~2027년3월21일", "2027년1월1일~2027년1월1일", "선착순 마감"):
            event = race(period)
            self.assertEqual(run(event), "")
            self.assertEqual(event, race(period))

    def test_odd_periods_are_removed_and_logged(self):
        for period, problem in (
            ("2026년12월4일~2026년3월20일", "마감이 접수 시작보다 빠름"),
            ("2026년12월4일~2027년3월22일", "마감이 대회 날보다 늦음"),
            ("2027년4월1일~2027년4월2일", "접수 시작이 대회 날보다 늦음"),
            ("2026년12월4일~2027년2월31일", "없는 날짜"),
        ):
            event = race(period)
            log = run(event)
            self.assertNotIn("registration_period", event)
            self.assertIn("::warning::", log)
            self.assertIn(problem, log)
            self.assertIn(period, log)

    def test_missing_values_do_not_crash(self):
        event = race(None, month=None)
        run(event)
        self.assertIsNone(period_problem(race("2026년12월4일~2027년3월20일", month=None)))


class CorrectionTest(unittest.TestCase):
    def test_every_entry_has_source_and_valid_period(self):
        for fix in CORRECTIONS.values():
            self.assertTrue(fix["source"].startswith("http"))
            if "registration_period" in fix:
                self.assertIsNone(period_problem(race(fix["registration_period"][1], month=12, day=31)))

    def test_known_wrong_value_is_replaced(self):
        event = race("2026년12월4일~2026년3월20일", event_id="42020")
        run(event)
        self.assertEqual(event["registration_period"], "2026년12월4일~2027년3월20일")

    def test_none_removes_known_value_only(self):
        event = race("2026년12월21일~2027년2월28일", event_id="41974")
        self.assertIn("바로잡음", run(event))
        self.assertNotIn("registration_period", event)
        event = race("2027년1월10일~2027년1월20일", event_id="41974")
        self.assertIn("원문이 바뀌어", run(event))
        self.assertEqual(event["registration_period"], "2027년1월10일~2027년1월20일")

    def test_changed_source_value_wins_and_is_logged(self):
        event = race("2026년12월4일~2027년2월20일", event_id="42020")
        self.assertIn("원문이 바뀌어", run(event))
        self.assertEqual(event["registration_period"], "2026년12월4일~2027년2월20일")

    def test_source_fixed_to_right_value_is_silent(self):
        event = race("2026년12월4일~2027년3월20일", event_id="42020")
        self.assertEqual(run(event), "")

    def test_misfiled_year(self):
        self.assertEqual(misfiled_years(["2027", "2028"]), ["2026"])
        self.assertEqual(misfiled_ids("2026", ["2027", "2028"]), {"42063"})
        self.assertEqual(misfiled_years(["2026", "2027"]), [])
        self.assertEqual(misfiled_years(["2028", "2029"]), [])


if __name__ == "__main__":
    unittest.main()
