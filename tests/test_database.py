"""Acceptance checks for SQLite order and menu workflows."""

import tempfile
import unittest
from pathlib import Path

import database


class DatabaseWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_canteen.db"
        database.DB_PATH = self.db_path
        database.initialize_database()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_menu_is_seeded_and_can_be_managed(self) -> None:
        menu = database.get_menu_items()
        self.assertGreaterEqual(len(menu), 1)
        item_id = database.add_menu_item("Test Brownie", "Desserts", 42.5)
        self.assertIn(item_id, [item["item_id"] for item in database.get_menu_items(available_only=True)])
        database.set_item_availability(item_id, False)
        self.assertNotIn(item_id, [item["item_id"] for item in database.get_menu_items(available_only=True)])

    def test_order_saves_multiple_items_total_and_status(self) -> None:
        menu = database.get_menu_items(available_only=True)
        first, second = menu[0], menu[1]
        order_id, total = database.create_order(
            "  Asha Kumar ", "1ab23cs045", {first["item_id"]: 2, second["item_id"]: 1}
        )
        expected = round(first["price"] * 2 + second["price"], 2)
        self.assertEqual(total, expected)
        details = database.get_order_details(order_id)
        self.assertEqual(len(details["items"]), 2)
        self.assertEqual(details["order"]["customer_name"], "Asha Kumar")
        self.assertEqual(details["order"]["usn"], "1AB23CS045")
        export_rows = database.get_order_export_rows(details["order"]["order_date"][:10])
        self.assertEqual(len(export_rows), 2)
        self.assertEqual(sum(row["line_total"] for row in export_rows), expected)

        database.update_order_status(order_id, "Completed")
        summary = database.get_daily_summary(details["order"]["order_date"][:10])
        self.assertEqual(summary["order_count"], 1)
        self.assertEqual(summary["sales_total"], expected)
        self.assertEqual(summary["item_count"], 3)

    def test_order_requires_student_and_at_least_one_item(self) -> None:
        with self.assertRaisesRegex(ValueError, "student name"):
            database.create_order(" ", "1AB23CS045", {1: 1})
        with self.assertRaisesRegex(ValueError, "at least one"):
            database.create_order("Asha", "1AB23CS045", {1: 0})


if __name__ == "__main__":
    unittest.main()
