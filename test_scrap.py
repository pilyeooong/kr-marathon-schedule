import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import scrap


def race(event_id, year):
    return {"event_id": event_id, "event_name": event_id, "year": year, "month": 1, "day": 1}


class LastYearTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        os.mkdir("marathon_data")

    def read(self, name):
        with open(f"marathon_data/{name}_latest-marathon-schedule.json" if name else
                  "marathon_data/latest-marathon-schedule.json", encoding="utf-8") as file:
            return [(e["event_id"], e["year"]) for e in json.load(file)]

    def collect(self, this_year, pages):
        """목록 페이지 대신 pages[연도]를 수집한 것처럼 main()을 돌린다."""
        asked, log = [], io.StringIO()

        def fetch(_url, year):
            asked.append(year)
            return year

        table = mock.Mock()
        with mock.patch.multiple(
            scrap, TARGET_YEARS=[str(this_year), str(this_year + 1)], fetch_html=fetch, parse_table=lambda _: table,
            extract_marathon_data=lambda _, year: [race(i, year) for i in pages.get(year, [])], misfiled_years=lambda _: [],
        ), mock.patch("sys.argv", ["scrap.py", "--no-detail"]), contextlib.redirect_stdout(log):
            scrap.main()
        return asked, log.getvalue()

    def test_last_year_stays_after_each_new_year(self):
        self.collect(2026, {"2026": ["a", "b"]})
        asked, _ = self.collect(2027, {"2027": ["c"]})
        self.assertEqual(asked, ["2027", "2028"])
        self.assertEqual(self.read(""), [("a", "2026"), ("b", "2026"), ("c", "2027")])
        self.collect(2027, {"2027": ["c", "d"]})
        self.assertEqual(self.read("2026"), [("a", "2026"), ("b", "2026")])
        self.assertEqual(self.read("2027"), [("c", "2027"), ("d", "2027")])
        self.collect(2028, {"2028": ["e"]})
        self.assertEqual(self.read(""), [("c", "2027"), ("d", "2027"), ("e", "2028")])

    def test_race_moved_to_this_year_is_kept_once(self):
        self.collect(2026, {"2026": ["a", "b"]})
        self.collect(2027, {"2027": ["b"]})
        self.assertEqual(self.read(""), [("a", "2026"), ("b", "2027")])

    def test_race_corrected_to_last_year_does_not_replace_its_file(self):
        self.collect(2026, {"2026": ["a", "b"]})
        with mock.patch.object(scrap, "apply_corrections", lambda events: events[0].update(year="2026")):
            self.collect(2027, {"2027": ["b", "c"]})
        self.assertEqual(self.read("2026"), [("a", "2026"), ("b", "2026")])
        self.assertEqual(self.read(""), [("a", "2026"), ("b", "2026"), ("c", "2027")])

    def test_broken_collection_does_not_replace_year_file(self):
        ids = ["a", "b", "c"]
        with mock.patch.object(scrap, "apply_corrections", lambda events: [e.update(region="서울") for e in events]):
            self.collect(2026, {"2026": ids})
            _, few = self.collect(2026, {"2026": ["a"]})
        _, no_detail = self.collect(2026, {"2026": ids})
        for log in (few, no_detail):
            self.assertIn("::warning::2026년 수집이 저장된 자료보다 절반 넘게 줄어", log)
        with open("marathon_data/2026_latest-marathon-schedule.json", encoding="utf-8") as file:
            self.assertEqual([(e["event_id"], e["region"]) for e in json.load(file)], [(i, "서울") for i in ids])

    def test_missing_or_broken_file_only_warns(self):
        for content in (None, "{"):
            if content:
                with open("marathon_data/2026_latest-marathon-schedule.json", "w") as file:
                    file.write(content)
            _, log = self.collect(2027, {"2027": ["c"]})
            self.assertIn("::warning::지난해 자료를 읽지 못해", log)
            self.assertEqual(self.read(""), [("c", "2027")])


if __name__ == "__main__":
    unittest.main()
