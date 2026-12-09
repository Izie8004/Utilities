"""Task list logic for the todo app.

This module has no screen code. The Kivy app calls it.

Data is saved as JSON in this shape:

    {
      "active_list_id": "<id of the list that is open>",
      "lists": [
        {
          "id": "<id>",
          "name": "My first list",
          "todos": [
            {"id": "<id>", "text": "Wash", "done": true, "category": "Home"}
          ]
        }
      ]
    }

Each change saves the file at once, so tasks stay between runs.
"""

import json
import uuid
from pathlib import Path

MAX_TASK_TEXT = 200
MAX_CATEGORY = 40
MAX_LIST_NAME = 60
DEFAULT_LIST_NAME = "My first list"


def _new_id():
    return uuid.uuid4().hex


def _default_data():
    return {
        "active_list_id": None,  # set below, once the list exists
        "lists": [{"id": _new_id(), "name": DEFAULT_LIST_NAME, "todos": []}],
    }


def _clean_task(item, seen_ids):
    """Turn one saved entry into a valid task, or None to drop it."""
    if not isinstance(item, dict) or not isinstance(item.get("text"), str):
        return None
    text = item["text"].strip()[:MAX_TASK_TEXT]
    if not text:
        return None
    task_id = str(item.get("id") or "")
    if not task_id or task_id in seen_ids:
        task_id = _new_id()
    seen_ids.add(task_id)
    category = item.get("category")
    if not isinstance(category, str):
        category = ""
    return {
        "id": task_id,
        "text": text,
        "done": bool(item.get("done", False)),
        "category": category.strip()[:MAX_CATEGORY],
    }


def _clean_list(item, seen_ids, seen_task_ids):
    """Turn one saved entry into a valid list, or None to drop it."""
    if not isinstance(item, dict):
        return None
    name = item.get("name")
    if not isinstance(name, str) or not name.strip():
        name = "Untitled list"
    list_id = str(item.get("id") or "")
    if not list_id or list_id in seen_ids:
        list_id = _new_id()
    seen_ids.add(list_id)
    todos = []
    raw_todos = item.get("todos")
    if isinstance(raw_todos, list):
        for raw in raw_todos:
            task = _clean_task(raw, seen_task_ids)
            if task is not None:
                todos.append(task)
    return {"id": list_id, "name": name.strip()[:MAX_LIST_NAME], "todos": todos}


def _data_from_flat_tasks(flat):
    """Old save format: one flat list of tasks. Make one named list."""
    seen_ids = set()
    todos = []
    for item in flat:
        task = _clean_task(item, seen_ids)
        if task is not None:
            todos.append(task)
    return {
        "active_list_id": None,
        "lists": [{"id": _new_id(), "name": DEFAULT_LIST_NAME, "todos": todos}],
    }


def load_data(path):
    """Read the save file at path. Always return valid data.

    - Missing file: start with one empty list. If an old tasks.json
      (flat list) sits next to it, bring those tasks over.
    - Bad JSON or wrong shape: start fresh with one empty list.
    - Old flat list inside the file: turn it into one named list.
    """
    path = Path(path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        old_file = path.with_name("tasks.json")
        if old_file.resolve() != path.resolve() and old_file.exists():
            try:
                with open(old_file, "r", encoding="utf-8") as f:
                    old = json.load(f)
            except (json.JSONDecodeError, OSError):
                old = None
            if isinstance(old, list):
                return _finish(_data_from_flat_tasks(old))
        return _finish(_default_data())
    except (json.JSONDecodeError, OSError):
        return _finish(_default_data())

    if isinstance(data, list):  # old flat format inside this file
        return _finish(_data_from_flat_tasks(data))
    if not isinstance(data, dict) or not isinstance(data.get("lists"), list):
        return _finish(_default_data())

    seen_list_ids = set()
    seen_task_ids = set()
    lists = []
    for item in data["lists"]:
        lst = _clean_list(item, seen_list_ids, seen_task_ids)
        if lst is not None:
            lists.append(lst)
    if not lists:
        return _finish(_default_data())
    result = {"lists": lists, "active_list_id": data.get("active_list_id")}
    return _finish(result)


def _finish(data):
    """Make sure there is at least one list and a valid active list id."""
    if not data.get("lists"):
        data = _default_data()
    ids = {lst["id"] for lst in data["lists"]}
    if data.get("active_list_id") not in ids:
        data["active_list_id"] = data["lists"][0]["id"]
    return data


def save_data(path, data):
    """Write the data dict to the JSON file at path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


class TodoLists:
    """All named lists and their tasks. Saves after each change."""

    def __init__(self, path):
        self.path = Path(path)
        self._data = load_data(self.path)
        self.save()  # write the clean shape back (also migrates old files)

    # --- the lists ---

    def lists(self):
        """Return copies of all lists as {"id", "name"} dicts, in order."""
        return [{"id": lst["id"], "name": lst["name"]} for lst in self._data["lists"]]

    def active_list_id(self):
        return self._data["active_list_id"]

    def active_list(self):
        """Return a copy of the open list, with its tasks."""
        lst = self._find_list(self._data["active_list_id"])
        return {
            "id": lst["id"],
            "name": lst["name"],
            "todos": [dict(todo) for todo in lst["todos"]],
        }

    def set_active_list(self, list_id):
        """Open the list with this id. Return False if there is none."""
        if self._find_list(list_id) is None:
            return False
        self._data["active_list_id"] = list_id
        self.save()
        return True

    def create_list(self, name):
        """Make a new empty list and open it. Return it, or None if no name."""
        name = str(name).strip()[:MAX_LIST_NAME]
        if not name:
            return None
        lst = {"id": _new_id(), "name": name, "todos": []}
        self._data["lists"].append(lst)
        self._data["active_list_id"] = lst["id"]
        self.save()
        return {"id": lst["id"], "name": lst["name"]}

    def rename_list(self, list_id, name):
        """Rename a list. Return False for a bad id or an empty name."""
        name = str(name).strip()[:MAX_LIST_NAME]
        if not name:
            return False
        lst = self._find_list(list_id)
        if lst is None:
            return False
        lst["name"] = name
        self.save()
        return True

    def delete_list(self, list_id):
        """Delete a list. The last list cannot be deleted."""
        if len(self._data["lists"]) <= 1:
            return False
        lst = self._find_list(list_id)
        if lst is None:
            return False
        self._data["lists"].remove(lst)
        if self._data["active_list_id"] == list_id:
            self._data["active_list_id"] = self._data["lists"][0]["id"]
        self.save()
        return True

    # --- tasks in the open list ---

    def tasks(self, category=None):
        """Return copies of tasks in the open list, in order.

        If category is given (and not empty), only tasks with that
        category come back.
        """
        todos = self._active()["todos"]
        if category:
            todos = [todo for todo in todos if todo["category"] == category]
        return [dict(todo) for todo in todos]

    def categories(self):
        """Return the sorted category names used in the open list."""
        found = {todo["category"] for todo in self._active()["todos"] if todo["category"]}
        return sorted(found)

    def add_task(self, text, category=""):
        """Add a task to the open list. Return it, or None if text is empty."""
        text = str(text).strip()[:MAX_TASK_TEXT]
        if not text:
            return None
        task = {
            "id": _new_id(),
            "text": text,
            "done": False,
            "category": str(category).strip()[:MAX_CATEGORY],
        }
        self._active()["todos"].append(task)
        self.save()
        return dict(task)

    def toggle_task(self, task_id):
        """Cross a task out, or bring it back. Return it, or None."""
        task = self._find_task(task_id)
        if task is None:
            return None
        task["done"] = not task["done"]
        self.save()
        return dict(task)

    def edit_task(self, task_id, text):
        """Change a task's text in place. Return it, or None if empty/bad id."""
        text = str(text).strip()[:MAX_TASK_TEXT]
        if not text:
            return None
        task = self._find_task(task_id)
        if task is None:
            return None
        task["text"] = text
        self.save()
        return dict(task)

    def delete_task(self, task_id):
        """Remove a task. Return True if it was there."""
        task = self._find_task(task_id)
        if task is None:
            return False
        self._active()["todos"].remove(task)
        self.save()
        return True

    def clear_completed(self):
        """Remove all crossed-out tasks from the open list. Return the count."""
        todos = self._active()["todos"]
        kept = [todo for todo in todos if not todo["done"]]
        removed = len(todos) - len(kept)
        if removed:
            self._active()["todos"] = kept
            self.save()
        return removed

    def counts(self):
        """Return {"remaining": not done, "total": all, "done": crossed out}."""
        todos = self._active()["todos"]
        done = sum(1 for todo in todos if todo["done"])
        return {"remaining": len(todos) - done, "total": len(todos), "done": done}

    # --- helpers ---

    def save(self):
        save_data(self.path, self._data)

    def _active(self):
        return self._find_list(self._data["active_list_id"])

    def _find_list(self, list_id):
        for lst in self._data["lists"]:
            if lst["id"] == list_id:
                return lst
        return None

    def _find_task(self, task_id):
        for todo in self._active()["todos"]:
            if todo["id"] == task_id:
                return todo
        return None
