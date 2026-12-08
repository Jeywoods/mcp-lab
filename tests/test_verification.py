import os
import tempfile
import time
import unittest
from unittest.mock import patch

import config
import store
import verification


class VerificationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        config.DB_PATH = os.path.join(self.tmp.name, "test.db")
        config.STUDENTS_FILE = os.path.join(self.tmp.name, "students.csv")
        with open(config.STUDENTS_FILE, "w", encoding="utf-8") as handle:
            handle.write("full_name,email\nИванов Иван Иванович,ivan@example.com\n")

        store.init()
        verification._students = None
        self.replies = []
        self.emails = []

        self.patches = [
            patch.object(
                verification.telegram,
                "send_message",
                side_effect=lambda chat_id, text: self.replies.append(text),
            ),
            patch.object(
                verification.gmail,
                "send_email",
                side_effect=lambda to, subject, body: self.emails.append((to, subject, body)),
            ),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in self.patches:
            item.stop()
        self.tmp.cleanup()

    def test_normalize_name(self):
        self.assertEqual(
            verification.normalize_name("  иванов   ИВАН Иванович "),
            "иванов иван иванович",
        )

    def test_unknown_name_is_rejected(self):
        verification.handle_message(1, "Я Сидоров Пётр Петрович")
        self.assertIn("не найдено", self.replies[-1])
        self.assertIsNone(store.get_pending(1))
        self.assertEqual(self.emails, [])

    def test_success_flow(self):
        verification.handle_message(1, "Я Иванов Иван Иванович")

        pending = store.get_pending(1)
        self.assertIsNotNone(pending)
        self.assertEqual(pending["email"], "ivan@example.com")
        self.assertRegex(pending["code"], r"^\d{6}$")
        self.assertEqual(len(self.emails), 1)
        self.assertIn(pending["code"], self.emails[0][2])
        self.assertIn("i***@example.com", self.replies[-1])

        verification.handle_message(1, pending["code"])

        self.assertTrue(store.is_trusted(1))
        self.assertIsNone(store.get_pending(1))
        self.assertEqual(self.replies[-1], verification.VERIFIED)

    def test_wrong_code_three_attempts(self):
        verification.handle_message(1, "Я Иванов Иван Иванович")
        code = store.get_pending(1)["code"]
        wrong = "000000" if code != "000000" else "111111"

        verification.handle_message(1, wrong)
        self.assertIn("Осталось попыток: 2", self.replies[-1])

        verification.handle_message(1, wrong)
        self.assertIn("Осталось попыток: 1", self.replies[-1])

        verification.handle_message(1, wrong)
        self.assertIn("исчерпаны", self.replies[-1])
        self.assertIsNone(store.get_pending(1))
        self.assertFalse(store.is_trusted(1))

    def test_expired_code(self):
        store.set_pending(1, "Иванов Иван Иванович", "ivan@example.com", "123456",
                          int(time.time()) - 1)
        verification.handle_message(1, "123456")
        self.assertIn("истёк", self.replies[-1])
        self.assertIsNone(store.get_pending(1))
        self.assertFalse(store.is_trusted(1))

    def test_messages_are_filtered_by_trust(self):
        store.add_trusted(1, "Иванов Иван Иванович", "ivan@example.com", 1)
        store.save_message(10, 1, "Student", None, "доверенное", 1, True)
        store.save_message(11, 2, "Stranger", None, "чужое", 1, False)

        trusted = store.get_messages(limit=10, only_trusted=True)
        self.assertEqual([m["update_id"] for m in trusted], [10])
        self.assertEqual(trusted[0]["sender_email"], "ivan@example.com")

        everything = store.get_messages(limit=10, only_trusted=False)
        self.assertEqual([m["update_id"] for m in everything], [10, 11])
        self.assertIsNone(everything[1]["sender_email"])

        after = store.get_messages(limit=10, offset=10, only_trusted=False)
        self.assertEqual([m["update_id"] for m in after], [11])


if __name__ == "__main__":
    unittest.main()
