import os
import re
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from app import app, get_db, initialize_database


class CasinoTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        app.config.update(
            TESTING=True,
            SECRET_KEY="test",
            DATABASE=os.path.join(self.folder.name, "test.db"),
            WTF_CSRF_ENABLED=False,
        )
        initialize_database()
        self.client = app.test_client()

    def tearDown(self):
        self.folder.cleanup()

    def register(self):
        return self.client.post("/register", data={
            "username": "student",
            "password": "test-password",
            "repeat_password": "test-password",
            "birth_date": "1990-01-01",
            "age_confirmed": "yes",
        }, follow_redirects=True)

    def query(self, sql, values=()):
        with app.app_context():
            return get_db().execute(sql, values).fetchone()

    def play_on(self, played_date):
        with patch("app.current_date", return_value=played_date):
            return self.client.post(
                "/game/dice", data={"stake": "1", "choice": "low"}
            )

    def test_registration_gives_starting_balance(self):
        response = self.register()
        user = self.query("SELECT balance FROM users WHERE username = 'student'")
        self.assertEqual(user["balance"], 10_000)
        self.assertIn(b"10 000", response.data)

    def test_registration_rejects_unconfirmed_and_underage_users(self):
        response = self.client.post("/register", data={
            "username": "unconfirmed",
            "password": "test-password",
            "repeat_password": "test-password",
            "birth_date": "1990-01-01",
        })
        self.assertEqual(response.status_code, 200)

        underage_birth_date = date.today().replace(year=date.today().year - 17).isoformat()
        self.client.post("/register", data={
            "username": "underage",
            "password": "test-password",
            "repeat_password": "test-password",
            "birth_date": underage_birth_date,
            "age_confirmed": "yes",
        })
        users = self.query("SELECT COUNT(*) AS count FROM users")
        self.assertEqual(users["count"], 0)

    def test_legacy_account_must_pass_age_check_before_login(self):
        self.register()
        with app.app_context():
            get_db().execute(
                "UPDATE users SET age_verified = 0 WHERE username = 'student'"
            )
            get_db().commit()

        prompt = self.client.post("/login", data={
            "username": "student",
            "password": "test-password",
        })
        self.assertEqual(prompt.status_code, 200)
        self.assertIn(b'name="birth_date"', prompt.data)

        underage_birth_date = date.today().replace(year=date.today().year - 17).isoformat()
        rejected = self.client.post("/login", data={
            "username": "student",
            "password": "test-password",
            "birth_date": underage_birth_date,
            "age_confirmed": "yes",
        })
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(
            self.query("SELECT age_verified FROM users WHERE username = 'student'")["age_verified"],
            0,
        )

        accepted = self.client.post("/login", data={
            "username": "student",
            "password": "test-password",
            "birth_date": "1990-01-01",
            "age_confirmed": "yes",
        })
        self.assertEqual(accepted.status_code, 302)
        self.assertEqual(
            self.query("SELECT age_verified FROM users WHERE username = 'student'")["age_verified"],
            1,
        )

    def test_old_refill_endpoint_is_removed(self):
        self.register()
        response = self.client.post("/refill")
        self.assertEqual(response.status_code, 404)

    def test_daily_reward_requires_seven_consecutive_days_and_is_one_time(self):
        self.register()
        first_day = date(2026, 1, 1)

        for day_offset in range(6):
            self.play_on(first_day + timedelta(days=day_offset))

        initial_balance = self.query(
            "SELECT balance FROM users WHERE username = 'student'"
        )["balance"]
        self.client.post("/daily-reward")
        balance_after_early_claim = self.query(
            "SELECT balance FROM users WHERE username = 'student'"
        )["balance"]
        self.assertEqual(balance_after_early_claim, initial_balance)

        for day_offset in range(7, 14):
            self.play_on(first_day + timedelta(days=day_offset))

        balance_before_claim = self.query(
            "SELECT balance FROM users WHERE username = 'student'"
        )["balance"]
        self.client.post("/daily-reward")
        balance_after_claim = self.query(
            "SELECT balance FROM users WHERE username = 'student'"
        )["balance"]
        self.assertEqual(balance_after_claim, balance_before_claim + 10_000)

        self.client.post("/daily-reward")
        balance_after_second_claim = self.query(
            "SELECT balance FROM users WHERE username = 'student'"
        )["balance"]
        claims = self.query(
            "SELECT COUNT(*) AS count FROM transactions WHERE kind = 'daily_reward'"
        )
        self.assertEqual(balance_after_second_claim, balance_after_claim)
        self.assertEqual(claims["count"], 1)

    def test_playing_saves_balance_and_history(self):
        self.register()
        response = self.client.post("/game/dice", data={"stake": "100", "choice": "low"})
        user = self.query("SELECT balance FROM users WHERE username = 'student'")
        game = self.query("SELECT * FROM transactions WHERE kind = 'game'")
        self.assertEqual(response.status_code, 302)
        self.assertIn(user["balance"], (9_900, 10_100))
        self.assertEqual(game["stake"], 100)

    def test_cannot_bet_more_than_balance(self):
        self.register()
        self.client.post("/game/slots", data={"stake": "10001"})
        user = self.query("SELECT balance FROM users WHERE username = 'student'")
        game = self.query("SELECT COUNT(*) AS count FROM transactions WHERE kind = 'game'")
        self.assertEqual(user["balance"], 10_000)
        self.assertEqual(game["count"], 0)

    def test_history_and_profile_open(self):
        self.register()
        games = self.client.get("/games")
        self.assertEqual(self.client.get("/history").status_code, 200)
        self.assertEqual(self.client.get("/profile").status_code, 200)
        self.assertIn("Золотые слоты".encode(), games.data)
        for filename in (
            "casino_host_1.jpg",
            "casino_host_2.jpg",
            "casino_host_3.jpg",
        ):
            self.assertIn(filename.encode(), games.data)

    def test_language_can_be_changed(self):
        self.client.post("/language", data={"language": "kk"})
        response = self.client.get("/")
        self.assertIn("BBCasino-ға қош келдіңіз".encode(), response.data)
        self.assertIn("Казиноның ойдан шығарылған командасы".encode(), response.data)

        self.register()
        self.client.post("/language", data={"language": "kk"})
        games = self.client.get("/games")
        self.assertIn("Алтын слоттар".encode(), games.data)

    def test_language_can_be_changed_with_csrf_enabled(self):
        app.config["WTF_CSRF_ENABLED"] = True
        self.addCleanup(app.config.update, WTF_CSRF_ENABLED=False)
        page = self.client.get("/")
        match = re.search(
            rb'<form action="/language".*?name="csrf_token" value="([^"]+)"',
            page.data,
            re.DOTALL,
        )
        self.assertIsNotNone(match)

        response = self.client.post(
            "/language",
            data={"language": "en", "csrf_token": match.group(1).decode()},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(b"Welcome to BBCasino", self.client.get("/").data)

    def test_forms_require_csrf_token(self):
        app.config["WTF_CSRF_ENABLED"] = True
        response = self.client.post("/language", data={"language": "en"})
        app.config["WTF_CSRF_ENABLED"] = False
        self.assertEqual(response.status_code, 400)

    def test_page_uses_bbcasino_brand_without_javascript(self):
        response = self.client.get("/")
        self.assertIn(b"BBCasino", response.data)
        self.assertNotIn(b"<script", response.data)

    def test_homepage_shows_age_notice_and_hero_photo(self):
        response = self.client.get("/")
        self.assertIn(b"18+", response.data)
        self.assertIn(b"5249233816163918730.jpg", response.data)
        english = self.client.post(
            "/language", data={"language": "en"}, follow_redirects=True
        )
        self.assertIn(b"Fictional casino team", english.data)

        for filename in (
            "5249233816163918730.jpg",
            "casino_host_1.jpg",
            "casino_host_2.jpg",
            "casino_host_3.jpg",
        ):
            image = self.client.get(f"/static/{filename}")
            self.assertEqual(image.status_code, 200)
            self.assertEqual(image.mimetype, "image/jpeg")
            image.close()


if __name__ == "__main__":
    unittest.main()
