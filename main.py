"""Todo Lists app for Android (Kivy).

Run this file on a computer to try the app:
    python main.py

On a phone, build an APK with Buildozer. See README.md.

Features:
- Add an activity, with an optional category.
- Tick an activity to cross it out. Tick again to bring it back.
- Edit an activity in place. Delete an activity.
- Filter activities by category.
- Clear all crossed-out activities with one tap.
- Use many named lists (new list, rename, delete list).

Tasks are saved in a JSON file (todos.json). On Android the file
is in the app's own folder (user_data_dir). On a computer it is
todos.json next to this script. All task rules live in
todo_logic.py; this file is only the screen.
"""

from functools import partial
from pathlib import Path

from kivy.app import App
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import escape_markup

from todo_logic import TodoLists

# Big touch sizes for a phone. dp means density-independent pixels.
ROW_HEIGHT = dp(64)
INPUT_HEIGHT = dp(56)
BUTTON_HEIGHT = dp(52)
FONT_SIZE = 20
ALL_CATEGORIES = "All categories"


def default_data_path(app=None):
    """Work out where to save todos.json."""
    if app is not None and getattr(app, "user_data_dir", None):
        return Path(app.user_data_dir) / "todos.json"
    return Path(__file__).with_name("todos.json")


class TodoApp(App):
    """Thin screen code. All task rules live in todo_logic.TodoLists."""

    def build(self):
        self.store = TodoLists(default_data_path(self))
        self.category_filter = ""  # "" means all categories
        self.editing_id = None
        self._syncing = False  # True while we set spinner values ourself

        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))

        title = Label(
            text="Todo Lists", font_size=28, size_hint_y=None, height=dp(42),
        )
        root.add_widget(title)

        # List bar: choose a list, or make / rename / delete one.
        list_bar = BoxLayout(orientation="horizontal", spacing=dp(6),
                             size_hint_y=None, height=BUTTON_HEIGHT)
        self.list_spinner = Spinner(
            text="", font_size=17, size_hint_x=1,
        )
        self.list_spinner.bind(text=self._on_list_chosen)
        list_bar.add_widget(self.list_spinner)
        for label, action in (
            ("New", self.ask_new_list),
            ("Rename", self.ask_rename_list),
            ("Delete list", self.ask_delete_list),
        ):
            button = Button(text=label, font_size=16, size_hint_x=None, width=dp(96))
            button.bind(on_press=partial(lambda _b, fn=action: fn()))
            list_bar.add_widget(button)
        root.add_widget(list_bar)

        # One new activity: text box and category box, then Add.
        inputs = BoxLayout(orientation="vertical", spacing=dp(6))
        top_row = BoxLayout(orientation="horizontal", spacing=dp(8),
                            size_hint_y=None, height=INPUT_HEIGHT)
        self.text_input = TextInput(
            hint_text="What do you need to do?", multiline=False,
            font_size=FONT_SIZE, size_hint_x=1,
        )
        self.text_input.bind(on_text_validate=lambda *_a: self.add_task())
        top_row.add_widget(self.text_input)
        add_button = Button(
            text="Add", font_size=FONT_SIZE, size_hint_x=None, width=dp(92),
        )
        add_button.bind(on_press=lambda *_a: self.add_task())
        top_row.add_widget(add_button)
        inputs.add_widget(top_row)

        self.category_input = TextInput(
            hint_text="Category (optional)", multiline=False, font_size=18,
            size_hint_y=None, height=dp(48),
        )
        self.category_input.bind(on_text_validate=lambda *_a: self.add_task())
        inputs.add_widget(self.category_input)
        root.add_widget(inputs)

        # Toolbar: counts, category filter, clear completed.
        toolbar = BoxLayout(orientation="horizontal", spacing=dp(6),
                            size_hint_y=None, height=dp(48))
        self.status_label = Label(
            text="", font_size=15, halign="left", valign="middle",
            size_hint_x=1,
        )
        self.status_label.bind(width=lambda inst, w: setattr(inst, "text_size", (w, inst.height)))
        toolbar.add_widget(self.status_label)

        self.filter_spinner = Spinner(
            text=ALL_CATEGORIES, font_size=15, size_hint_x=None, width=dp(150),
        )
        self.filter_spinner.bind(text=self._on_filter_chosen)
        toolbar.add_widget(self.filter_spinner)

        self.clear_button = Button(
            text="Clear done", font_size=15, size_hint_x=None, width=dp(112),
        )
        self.clear_button.bind(on_press=lambda *_a: self.ask_clear_completed())
        toolbar.add_widget(self.clear_button)
        root.add_widget(toolbar)

        # Scrollable list. The user scrolls with a finger.
        self.task_list = GridLayout(cols=1, spacing=dp(8),
                                    size_hint_y=None, padding=(0, dp(4)))
        self.task_list.bind(minimum_height=self.task_list.setter("height"))
        scroll = ScrollView(size_hint=(1, 1))
        scroll.add_widget(self.task_list)
        root.add_widget(scroll)

        self.refresh()
        return root

    # --- task actions: call the logic, then redraw ---

    def add_task(self):
        task = self.store.add_task(self.text_input.text, self.category_input.text)
        if task is not None:
            self.text_input.text = ""
            self.category_input.text = ""
            self.refresh()

    def toggle_task(self, task_id):
        self.store.toggle_task(task_id)
        self.refresh()

    def delete_task(self, task_id):
        if self.editing_id == task_id:
            self.editing_id = None
        self.store.delete_task(task_id)
        self.refresh()

    def start_edit(self, task_id):
        self.editing_id = task_id
        self.refresh()

    def cancel_edit(self):
        self.editing_id = None
        self.refresh()

    def save_edit(self, task_id, new_text):
        if self.store.edit_task(task_id, new_text) is not None:
            self.editing_id = None
            self.refresh()

    def set_category_filter(self, category):
        self.category_filter = category or ""
        self.refresh()

    # --- named lists ---

    def create_list_named(self, name):
        if self.store.create_list(name) is not None:
            self.editing_id = None
            self.category_filter = ""
            self.refresh()

    def rename_active_list(self, name):
        if self.store.rename_list(self.store.active_list_id(), name):
            self.refresh()

    def delete_active_list(self):
        if self.store.delete_list(self.store.active_list_id()):
            self.editing_id = None
            self.category_filter = ""
            self.refresh()

    def clear_completed_tasks(self):
        if self.store.clear_completed():
            self.refresh()

    # --- popups: ask for a name, or ask to be sure ---

    def ask_new_list(self):
        self._ask_text(
            "New list", "Name for the new list:", "",
            lambda name: self.create_list_named(name),
        )

    def ask_rename_list(self):
        self._ask_text(
            "Rename list", "New name for this list:",
            self.store.active_list()["name"],
            lambda name: self.rename_active_list(name),
        )

    def ask_delete_list(self):
        active = self.store.active_list()
        if len(self.store.lists()) <= 1:
            self._show_message("Delete list", "You need at least one list.")
            return
        self._ask_confirm(
            "Delete list",
            f'Delete the list "{active["name"]}" and all its activities?',
            "Delete", self.delete_active_list,
        )

    def ask_clear_completed(self):
        self._ask_confirm(
            "Clear completed",
            "Remove all completed activities from this list?",
            "Clear", self.clear_completed_tasks,
        )

    def _ask_text(self, title, prompt, initial, on_save):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text=prompt, font_size=18,
                             size_hint_y=None, height=dp(36), halign="left"))
        text_input = TextInput(
            text=initial, multiline=False, font_size=FONT_SIZE,
            size_hint_y=None, height=INPUT_HEIGHT,
        )
        box.add_widget(text_input)
        row = self._button_row()
        popup = Popup(title=title, content=box, size_hint=(0.92, None), height=dp(230))
        done = {"saved": False}

        def save(*_args):
            if not done["saved"]:
                done["saved"] = True
                on_save(text_input.text)
            popup.dismiss()

        row.children[1].bind(on_press=save)                   # Save button
        row.children[0].bind(on_press=lambda *_a: popup.dismiss())  # Cancel
        text_input.bind(on_text_validate=save)
        popup.open()

    def _ask_confirm(self, title, message, confirm_text, on_confirm):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text=message, font_size=18, halign="left",
                             valign="middle", size_hint=(1, 1)))
        row = self._button_row(confirm_text)
        popup = Popup(title=title, content=box, size_hint=(0.92, None), height=dp(210))
        row.children[1].bind(
            on_press=lambda *_a: (on_confirm(), popup.dismiss()))
        row.children[0].bind(on_press=lambda *_a: popup.dismiss())  # Cancel
        popup.open()

    def _show_message(self, title, message):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text=message, font_size=18, halign="left",
                             valign="middle", size_hint=(1, 1)))
        row = self._button_row("OK")
        popup = Popup(title=title, content=box, size_hint=(0.92, None), height=dp(190))
        # Only one button here, so it is the first (and only) child.
        row.children[0].bind(on_press=lambda *_a: popup.dismiss())
        popup.open()

    def _button_row(self, save_text="Save"):
        """Cancel on the left, the main button on the right. Tall buttons."""
        row = BoxLayout(orientation="horizontal", spacing=dp(8),
                        size_hint_y=None, height=BUTTON_HEIGHT)
        # Children come back in reverse order in Kivy, so add Save first
        # to keep children[0] = Cancel and children[1] = Save/confirm.
        save_button = Button(text=save_text, font_size=18)
        cancel_button = Button(text="Cancel", font_size=18)
        row.add_widget(save_button)
        row.add_widget(cancel_button)
        return row

    # --- spinner events ---

    def _on_list_chosen(self, _spinner, text):
        if self._syncing:
            return
        for lst in self.store.lists():
            if lst["name"] == text and lst["id"] != self.store.active_list_id():
                self.store.set_active_list(lst["id"])
                self.editing_id = None
                self.category_filter = ""
                self.refresh()
                return

    def _on_filter_chosen(self, _spinner, text):
        if self._syncing:
            return
        self.category_filter = "" if text == ALL_CATEGORIES else text
        self.refresh()

    def _on_check_changed(self, task_id, _checkbox, _active):
        self.toggle_task(task_id)

    # --- drawing ---

    def refresh(self):
        self._syncing = True
        try:
            # List spinner
            names = [lst["name"] for lst in self.store.lists()]
            self.list_spinner.values = names
            self.list_spinner.text = self.store.active_list()["name"]

            # Category filter spinner
            categories = self.store.categories()
            if self.category_filter and self.category_filter not in categories:
                self.category_filter = ""
            self.filter_spinner.values = [ALL_CATEGORIES] + categories
            self.filter_spinner.text = (
                self.category_filter if self.category_filter else ALL_CATEGORIES
            )
        finally:
            self._syncing = False

        counts = self.store.counts()
        word = "activity" if counts["total"] == 1 else "activities"
        self.status_label.text = (
            f"{counts['remaining']} left to do, {counts['total']} {word}"
        )
        self.clear_button.disabled = counts["done"] == 0

        self.task_list.clear_widgets()
        visible = self.store.tasks(self.category_filter or None)
        if not visible:
            if counts["total"] == 0:
                message = "No activities yet.\nType one above and press Add."
            else:
                message = "No activities match this filter."
            self.task_list.add_widget(Label(
                text=message, font_size=FONT_SIZE, halign="center",
                valign="middle", size_hint_y=None, height=ROW_HEIGHT * 2,
                color=(0.55, 0.55, 0.55, 1),
            ))
            return
        for task in visible:
            self.task_list.add_widget(self._make_row(task))

    def _make_row(self, task):
        if self.editing_id == task["id"]:
            return self._make_edit_row(task)

        row = BoxLayout(orientation="horizontal", spacing=dp(6),
                        size_hint_y=None, height=ROW_HEIGHT)

        # A big checkbox. Tick it to cross the task out.
        checkbox = CheckBox(active=task["done"], size_hint_x=None, width=dp(52))
        checkbox.bind(active=partial(self._on_check_changed, task["id"]))
        row.add_widget(checkbox)

        # [s]...[/s] crosses the text out. The category sits below it.
        text = escape_markup(task["text"])
        if task["done"]:
            text = f"[s]{text}[/s]"
        if task["category"]:
            text += (
                f"\n[color=#999999][size=15]"
                f"{escape_markup(task['category'])}[/size][/color]"
            )
        label = Label(
            text=text, markup=True, font_size=FONT_SIZE,
            halign="left", valign="middle", size_hint=(1, 1),
            color=(0.6, 0.6, 0.6, 1) if task["done"] else (1, 1, 1, 1),
        )
        # Keep the text inside the label width, so it wraps on a phone.
        label.bind(width=lambda inst, w: setattr(inst, "text_size", (w, inst.height)))
        row.add_widget(label)

        edit_button = Button(text="Edit", font_size=17,
                             size_hint_x=None, width=dp(68))
        edit_button.bind(on_press=partial(
            lambda _b, tid=task["id"]: self.start_edit(tid)))
        row.add_widget(edit_button)

        delete_button = Button(text="Delete", font_size=17,
                               size_hint_x=None, width=dp(88))
        delete_button.bind(on_press=partial(
            lambda _b, tid=task["id"]: self.delete_task(tid)))
        row.add_widget(delete_button)

        row._checkbox = checkbox  # kept for checks and tests
        return row

    def _make_edit_row(self, task):
        row = BoxLayout(orientation="horizontal", spacing=dp(6),
                        size_hint_y=None, height=ROW_HEIGHT)

        checkbox = CheckBox(active=task["done"], size_hint_x=None,
                            width=dp(52), disabled=True)
        row.add_widget(checkbox)

        edit_input = TextInput(
            text=task["text"], multiline=False, font_size=FONT_SIZE,
            size_hint_x=1,
        )
        edit_input.bind(on_text_validate=partial(
            lambda _i, tid=task["id"], inp=edit_input: self.save_edit(tid, inp.text)))
        row.add_widget(edit_input)

        save_button = Button(text="Save", font_size=17,
                             size_hint_x=None, width=dp(80))
        save_button.bind(on_press=partial(
            lambda _b, tid=task["id"], inp=edit_input: self.save_edit(tid, inp.text)))
        row.add_widget(save_button)

        cancel_button = Button(text="Cancel", font_size=17,
                               size_hint_x=None, width=dp(88))
        cancel_button.bind(on_press=lambda *_a: self.cancel_edit())
        row.add_widget(cancel_button)

        row._checkbox = checkbox
        row._edit_input = edit_input
        return row


if __name__ == "__main__":
    TodoApp().run()
