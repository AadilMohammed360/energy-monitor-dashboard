import unittest

from energy_dashboard import create_app


class DashboardRoutesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app({"TESTING": True})

    def setUp(self):
        self.client = self.app.test_client()

    def test_dashboard_pages_render(self):
        for path in ("/", "/patterns", "/forecast", "/readings"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)

    def test_invalid_date_range_is_reported(self):
        response = self.client.get(
            "/?from_date=2016-02-01&to_date=2016-01-01"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"start date must be on or before", response.data)

    def test_readings_table_filters_and_paginates(self):
        response = self.client.get(
            "/api/readings",
            query_string={
                "draw": "4",
                "start": "5",
                "length": "10",
                "from_date": "2016-01-11",
                "to_date": "2016-01-11",
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["draw"], 4)
        self.assertEqual(payload["recordsTotal"], 42)
        self.assertEqual(payload["recordsFiltered"], 42)
        self.assertEqual(len(payload["data"]), 10)

    def test_holdout_scoring_matches_notebook_period(self):
        data = self.app.extensions["energy_dashboard"]
        scored = data.readings.loc[data.readings["predicted_Wh"].notna()]
        self.assertEqual(len(scored), 2939)
        self.assertEqual(int(scored["is_anomaly"].sum()), 35)
        response = self.client.get("/forecast")
        self.assertIn(b"26.72", response.data)
        self.assertIn(b"9.9%", response.data)

    def test_readings_table_searches_within_date_filter(self):
        response = self.client.get(
            "/api/readings",
            query_string={
                "draw": "1",
                "start": "0",
                "length": "25",
                "search[value]": "2016-01-11 17:00",
                "from_date": "2016-01-11",
                "to_date": "2016-01-11",
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["recordsTotal"], 42)
        self.assertEqual(payload["recordsFiltered"], 1)
        self.assertEqual(payload["data"][0]["date"], "2016-01-11 17:00")

    def test_health_endpoint_reports_loaded_source(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")
        self.assertEqual(response.get_json()["rows"], 19735)


if __name__ == "__main__":
    unittest.main()
