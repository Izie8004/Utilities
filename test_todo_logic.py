"""Tests for todo_logic. Run with:  python -m unittest -v"""

import json
import tempfile
import unittest
from pathlib import Path

from todo_logic import TodoLists, load_data, save_data


class TodoListsTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.path = self.dir / "todos.json"
        self.store = TodoLists(self.path)

    def add(self, text, category=""):
        task = self.store.add_task(text, category)
        self.assertIsNotNone(task, f"add_task({text!r}) failed")
        return task

    # --- start up and save/load ---

    def test_starts_with_one_empty_list(self):
        self.assertEqual(len(self.store.lists()), 1)
        self.assertEqual(self.store.lists()[0]["name"], "My first list")
        self.assertEqual(self.store.tasks(), [])
        self.assertEqual(self.store.counts(),
                         {"remaining": 0, "total": 0, "done": 0})

    def test_tasks_stay_saved_between_runs(self):
        self.add("Buy milk")
        second = self.add("Call mom", "Home")
        self.store.toggle_task(second["id"])

        reopened = TodoLists(self.path)
        self.assertEqual(
            [(t["text"], t["done"], t["category"]) for t in reopened.tasks()],
            [("Buy milk", False, ""), ("Call mom", True, "Home")],
        )
        # The file on disk has the same shape.
        on_disk = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["active_list_id"], reopened.active_list_id())
        self.assertEqual(len(on_disk["lists"]), 1)

    def test_bad_file_starts_fresh(self):
        self.path.write_text("{not json", encoding="utf-8")
        store = TodoLists(self.path)
        self.assertEqual(len(store.lists()), 1)
        self.assertEqual(store.tasks(), [])

    def test_wrong_shape_entries_are_dropped(self):
        self.path.write_text(json.dumps({
            "lists": [{
                "id": "L1", "name": "Home", "todos": [
                    {"id": "t1", "text": "Ok"},
                    {"nope": 1},
                    "junk",
                    {"id": "t2", "text": "Done", "done": True},
                ],
            }],
        }), encoding="utf-8")
        store = TodoLists(self.path)
        self.assertEqual([t["text"] for t in store.tasks()], ["Ok", "Done"])

    def test_old_flat_list_file_is_migrated(self):
        # The pre-Kivy save format: one flat list, no named lists.
        self.path.write_text(json.dumps([
            {"text": "Wash", "done": True},
            {"text": "Cook", "done": True},
        ]), encoding="utf-8")
        store = TodoLists(self.path)
        self.assertEqual(len(store.lists()), 1)
        self.assertEqual(store.lists()[0]["name"], "My first list")
        self.assertEqual([t["text"] for t in store.tasks()], ["Wash", "Cook"])
        self.assertEqual(store.counts()["done"], 2)

    def test_old_tasks_json_next_to_file_is_brought_over(self):
        # The Tkinter version saved tasks.json. Bring those tasks in once.
        # setUp() already made todos.json, so use a fresh folder here.
        fresh_dir = Path(tempfile.mkdtemp())
        old = fresh_dir / "tasks.json"
        old.write_text(json.dumps([{"text": "Call Prof", "done": False}]),
                       encoding="utf-8")
        store = TodoLists(fresh_dir / "todos.json")
        self.assertEqual([t["text"] for t in store.tasks()], ["Call Prof"])

    def test_load_and_save_functions(self):
        data = {"active_list_id": "x",
                "lists": [{"id": "x", "name": "L", "todos": []}]}
        save_data(self.path, data)
        self.assertEqual(load_data(self.path), data)

    # --- add / tick / untick / delete / edit ---

    def test_add_trims_and_limits(self):
        task = self.add("  Buy milk  ")
        self.assertEqual(task["text"], "Buy milk")

    def test_add_empty_text_does_nothing(self):
        self.assertIsNone(self.store.add_task(""))
        self.assertIsNone(self.store.add_task("   "))
        self.assertEqual(self.store.tasks(), [])

    def test_toggle_and_untoggle(self):
        task = self.add("Call mom")
        self.assertTrue(self.store.toggle_task(task["id"])["done"])
        self.assertFalse(self.store.toggle_task(task["id"])["done"])

    def test_toggle_unknown_id(self):
        self.assertIsNone(self.store.toggle_task("no-such-id"))

    def test_edit_in_place(self):
        task = self.add("Cook")
        edited = self.store.edit_task(task["id"], "Cook dinner")
        self.assertEqual(edited["text"], "Cook dinner")
        self.assertEqual(self.store.tasks()[0]["text"], "Cook dinner")

    def test_edit_empty_text_is_ignored(self):
        task = self.add("Cook")
        self.assertIsNone(self.store.edit_task(task["id"], "  "))
        self.assertEqual(self.store.tasks()[0]["text"], "Cook")

    def test_delete(self):
        first = self.add("One")
        self.add("Two")
        self.assertTrue(self.store.delete_task(first["id"]))
        self.assertEqual([t["text"] for t in self.store.tasks()], ["Two"])
        self.assertFalse(self.store.delete_task(first["id"]))

    # --- categories and filter ---

    def test_categories_list(self):
        self.add("Wash", "Home")
        self.add("Call mom", "Phone")
        self.add("Clean", "Home")
        self.add("No category")
        self.assertEqual(self.store.categories(), ["Home", "Phone"])

    def test_filter_by_category(self):
        self.add("Wash", "Home")
        self.add("Call mom", "Phone")
        self.assertEqual([t["text"] for t in self.store.tasks("Home")], ["Wash"])
        self.assertEqual(len(self.store.tasks()), 2)
        self.assertEqual(len(self.store.tasks("")), 2)

    def test_category_is_trimmed_and_limited(self):
        task = self.add("Wash", "  Home  ")
        self.assertEqual(task["category"], "Home")

    # --- clear completed ---

    def test_clear_completed(self):
        done = self.add("Wash")
        self.add("Cook")
        self.store.toggle_task(done["id"])
        self.assertEqual(self.store.clear_completed(), 1)
        self.assertEqual([t["text"] for t in self.store.tasks()], ["Cook"])
        self.assertEqual(self.store.clear_completed(), 0)

    # --- many named lists ---

    def test_new_list_becomes_active_and_is_empty(self):
        self.add("In first list")
        created = self.store.create_list("Work")
        self.assertEqual(created["name"], "Work")
        self.assertEqual(self.store.active_list_id(), created["id"])
        self.assertEqual(self.store.tasks(), [])

    def test_tasks_stay_in_their_own_list(self):
        first_id = self.store.active_list_id()
        self.add("Home task")
        work = self.store.create_list("Work")
        self.add("Work task")
        self.assertTrue(self.store.set_active_list(first_id))
        self.assertEqual([t["text"] for t in self.store.tasks()], ["Home task"])

    def test_create_list_needs_a_name(self):
        self.assertIsNone(self.store.create_list("  "))
        self.assertEqual(len(self.store.lists()), 1)

    def test_rename_list(self):
        list_id = self.store.active_list_id()
        self.assertTrue(self.store.rename_list(list_id, "  Chores  "))
        self.assertEqual(self.store.active_list()["name"], "Chores")
        self.assertFalse(self.store.rename_list(list_id, " "))
        self.assertFalse(self.store.rename_list("bad-id", "X"))

    def test_last_list_cannot_be_deleted(self):
        self.assertFalse(self.store.delete_list(self.store.active_list_id()))
        self.assertEqual(len(self.store.lists()), 1)

    def test_delete_list_moves_to_another_list(self):
        first_id = self.store.active_list_id()
        work = self.store.create_list("Work")
        self.assertTrue(self.store.delete_list(work["id"]))
        self.assertEqual(self.store.active_list_id(), first_id)
        self.assertEqual([lst["name"] for lst in self.store.lists()],
                         ["My first list"])

    def test_set_active_list_bad_id(self):
        self.assertFalse(self.store.set_active_list("bad-id"))


if __name__ == "__main__":
    unittest.main()
