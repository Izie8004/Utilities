"""Simple desktop todo list.

Run:  python todo_app.py      (or: py todo_app.py)

Tasks are saved in tasks.json in the same folder as this script.
"""

import json
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path

DATA_FILE = Path(__file__).with_name("tasks.json")


def load_tasks():
    """Read tasks from the JSON file. Return [] if the file is missing or bad."""
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []
    if not isinstance(data, list):
        return []
    # Keep only valid entries: {"text": str, "done": bool}
    tasks = []
    for item in data:
        if isinstance(item, dict) and isinstance(item.get("text"), str):
            tasks.append({"text": item["text"], "done": bool(item.get("done", False))})
    return tasks


def save_tasks(tasks):
    """Write the task list to the JSON file."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=2, ensure_ascii=False)


class TodoApp:
    def __init__(self, root):
        self.root = root
        self.tasks = load_tasks()

        self.normal_font = tkfont.Font(family="Segoe UI", size=11)
        self.strike_font = tkfont.Font(family="Segoe UI", size=11, overstrike=True)

        root.title("Todo List")
        root.geometry("420x460")
        root.minsize(320, 260)

        # Top row: text entry and Add button
        entry_row = tk.Frame(root, padx=10, pady=10)
        entry_row.pack(fill="x")

        self.new_task_var = tk.StringVar()
        self.entry = tk.Entry(entry_row, textvariable=self.new_task_var, font=self.normal_font)
        self.entry.pack(side="left", fill="x", expand=True, ipady=3)
        self.entry.bind("<Return>", lambda event: self.add_task())
        tk.Button(entry_row, text="Add", width=6, command=self.add_task).pack(side="left", padx=(6, 0))

        # Scrollable area that holds one row per task
        list_area = tk.Frame(root)
        list_area.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(list_area, highlightthickness=0)
        scrollbar = tk.Scrollbar(list_area, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.task_frame = tk.Frame(self.canvas)
        self.task_window = self.canvas.create_window((0, 0), window=self.task_frame, anchor="nw")
        self.task_frame.bind("<Configure>", self._on_frame_resize)
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        self.status = tk.Label(root, text="", anchor="w", padx=10, pady=4, fg="#666666")
        self.status.pack(fill="x")

        self.refresh_list()
        self.entry.focus_set()

    # --- data actions ---

    def add_task(self):
        text = self.new_task_var.get().strip()
        if not text:
            return
        self.tasks.append({"text": text, "done": False})
        self.new_task_var.set("")
        self._commit()
        self.entry.focus_set()

    def toggle_task(self, index):
        self.tasks[index]["done"] = not self.tasks[index]["done"]
        self._commit()

    def delete_task(self, index):
        del self.tasks[index]
        self._commit()

    def _commit(self):
        save_tasks(self.tasks)
        self.refresh_list()

    # --- display ---

    def refresh_list(self):
        """Rebuild the task rows from self.tasks."""
        for child in self.task_frame.winfo_children():
            child.destroy()

        if not self.tasks:
            tk.Label(
                self.task_frame, text="No tasks yet. Type one above and press Add.",
                font=self.normal_font, fg="#888888", pady=12,
            ).pack(anchor="w", padx=12)
        else:
            for index, task in enumerate(self.tasks):
                self._make_row(index, task)

        done_count = sum(1 for t in self.tasks if t["done"])
        self.status.config(text=f"{len(self.tasks)} task(s), {done_count} done")
        self.task_frame.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _make_row(self, index, task):
        row = tk.Frame(self.task_frame, pady=2)
        row.pack(fill="x")

        checked = tk.BooleanVar(value=task["done"])
        check = tk.Checkbutton(
            row, variable=checked,
            command=lambda i=index: self.toggle_task(i),
            bg=row.cget("bg"),
        )
        check.pack(side="left", padx=(10, 0))

        # A crossed-out label when the task is done
        label = tk.Label(
            row, text=task["text"], anchor="w", justify="left",
            font=self.strike_font if task["done"] else self.normal_font,
            fg="#999999" if task["done"] else "#000000",
            wraplength=280,
        )
        label.pack(side="left", fill="x", expand=True, padx=(2, 6))

        tk.Button(
            row, text="Delete", command=lambda i=index: self.delete_task(i),
        ).pack(side="right", padx=(0, 10))

    def _on_frame_resize(self, event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_resize(self, event):
        # Make the rows use the full width of the scroll area
        self.canvas.itemconfigure(self.task_window, width=event.width)

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


def main():
    root = tk.Tk()
    TodoApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
