"""Todo Lists app for Android (Kivy).

Run this file on a computer to try the app:
    python main.py

On a phone, build an APK with Buildozer. See README.md.

Features:
- Add an activity, with an optional category.
- Tick an activity to cross it out. Tick again to bring it back.
- The add box takes many lines: one activity for each line. The round
  + button adds only the line where the cursor is.
- Round ticks instead of square boxes.
- Use many named lists (new list, rename, delete list).
- Tap and hold a list or an activity to see its options (open, rename,
  edit, delete).

Tasks are saved in a JSON file (todos.json). On Android the file
is in the app's own folder (user_data_dir). On a computer it is
todos.json next to this script. All task rules live in
todo_logic.py; this file is only the screen.

Screens: the first screen shows every list as a card. Tap a card to
open that list. The round + button at the bottom right asks for a new
list name.

Look and feel: soft light background, white rounded cards, one
indigo accent colour. All colours are in the THEME block below.
"""

from functools import partial
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import BooleanProperty, ListProperty, NumericProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import escape_markup, platform

from todo_logic import TodoLists

# --- THEME: every colour and size of the app lives here -------------

BACKGROUND = (0.949, 0.957, 0.969, 1)   # page behind the cards
SURFACE = (1, 1, 1, 1)                  # card and input fill
ACCENT = (0.294, 0.259, 0.898, 1)       # buttons, checkbox, focus
ACCENT_DOWN = (0.231, 0.200, 0.760, 1)  # accent while pressed
TEXT = (0.106, 0.122, 0.165, 1)         # main text
MUTED = (0.435, 0.463, 0.529, 1)        # second level text
FAINT = (0.639, 0.667, 0.729, 1)        # hints and empty state
QUIET = (0.937, 0.945, 0.961, 1)        # small grey buttons
QUIET_DOWN = (0.882, 0.898, 0.925, 1)
BORDER = (0.867, 0.886, 0.922, 1)       # input outline
CARET = (0.106, 0.122, 0.165, 1)        # the typing cursor
DISABLED_BG = (0.898, 0.910, 0.937, 1)
DISABLED_FG = (0.639, 0.667, 0.729, 1)

# Big touch sizes for a phone. dp means density-independent pixels.
ROW_HEIGHT = dp(76)
INPUT_HEIGHT = dp(56)
BUTTON_HEIGHT = dp(52)
FONT_SIZE = 20
HOLD_SECONDS = 0.5   # a finger held this long counts as a long press
ALL_CATEGORIES = "All categories"

# Android keyboard type for normal typing: text class plus autocorrect.
# This is what makes the phone keyboard show word suggestions.
ANDROID_TEXT_INPUT = 1 | 32768  # TYPE_CLASS_TEXT | TYPE_TEXT_FLAG_AUTO_CORRECT


def ask_android_for_suggestions():
    """Ask Android for a normal typing keyboard, so word suggestions show.

    The keyboard code inside Kivy asks Android for a "visible password"
    keyboard on a phone. That kind of keyboard has no word suggestions
    and no autocorrect, so typing feels like a password box. This call
    switches to a normal text keyboard and opens the keyboard again.

    On a computer this does nothing.
    """
    if platform != "android":
        return
    try:
        from android.runnable import run_on_ui_thread
        from jnius import autoclass
    except Exception:
        return

    @run_on_ui_thread
    def apply():
        try:
            autoclass("org.kivy.android.PythonActivity").changeKeyboard(
                ANDROID_TEXT_INPUT)
        except Exception:
            pass

    apply()


def default_data_path(app=None):
    """Work out where to save todos.json."""
    if app is not None and getattr(app, "user_data_dir", None):
        return Path(app.user_data_dir) / "todos.json"
    return Path(__file__).with_name("todos.json")


# --- small building blocks ------------------------------------------


class Card(BoxLayout):
    """A white, rounded panel. Cards hold the other widgets."""

    fill = ListProperty(SURFACE)
    outline = ListProperty((0, 0, 0, 0))
    radius = NumericProperty(dp(18))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            self._fill = Color(*self.fill)
            self._rect = RoundedRectangle(radius=[self.radius])
            self._outline = Color(*self.outline)
            self._line = Line(width=1)
        self.bind(pos=self._redraw, size=self._redraw, radius=self._redraw,
                  fill=self._refill, outline=self._refill)
        self._redraw()
        self._refill()

    def _redraw(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._rect.radius = [self.radius]
        self._line.rounded_rectangle = (
            self.x, self.y, self.width, self.height, self.radius)

    def _refill(self, *_args):
        self._fill.rgba = self.fill
        self._outline.rgba = self.outline


class SurfaceButton(Button):
    """A button with a rounded, drawn background.

    Use primary_button() or quiet_button(); do not style it by hand.
    """

    fill = ListProperty(ACCENT)
    fill_down = ListProperty(ACCENT_DOWN)
    label_color = ListProperty((1, 1, 1, 1))
    radius = NumericProperty(dp(14))

    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        super().__init__(**kwargs)
        with self.canvas.before:
            self._fill = Color(*self.fill)
            self._rect = RoundedRectangle(radius=[self.radius])
        self.bind(pos=self._redraw, size=self._redraw, radius=self._redraw,
                  state=self._repaint, disabled=self._repaint,
                  fill=self._repaint, fill_down=self._repaint,
                  label_color=self._repaint)
        self._redraw()
        self._repaint()

    def _redraw(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._rect.radius = [self.radius]

    def _repaint(self, *_args):
        if self.disabled:
            self._fill.rgba = DISABLED_BG
            self.color = DISABLED_FG
        elif self.state == "down":
            self._fill.rgba = self.fill_down
            self.color = self.label_color
        else:
            self._fill.rgba = self.fill
            self.color = self.label_color


def primary_button(text, **kwargs):
    """The main action of a screen or card: indigo, white text."""
    kwargs.setdefault("fill", ACCENT)
    kwargs.setdefault("fill_down", ACCENT_DOWN)
    kwargs.setdefault("label_color", (1, 1, 1, 1))
    return SurfaceButton(text=text, **kwargs)


def quiet_button(text, **kwargs):
    """A small second-level action: light grey, dark text."""
    kwargs.setdefault("fill", QUIET)
    kwargs.setdefault("fill_down", QUIET_DOWN)
    kwargs.setdefault("label_color", TEXT)
    return SurfaceButton(text=text, **kwargs)


class RoundedInput(TextInput):
    """A text box that matches the cards: white, rounded, thin outline."""

    radius = NumericProperty(dp(14))

    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_active", "")
        kwargs.setdefault("background_disabled_normal", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("foreground_color", TEXT)
        kwargs.setdefault("cursor_color", ACCENT)
        kwargs.setdefault("hint_text_color", FAINT)
        kwargs.setdefault("selection_color", (0.294, 0.259, 0.898, 0.3))
        kwargs.setdefault("padding", [dp(14), dp(14), dp(14), dp(14)])
        kwargs.setdefault("font_size", FONT_SIZE)
        # Ask the phone keyboard for word suggestions and autocorrect.
        # This only happens when the input type is plain text.
        kwargs.setdefault("input_type", "text")
        kwargs.setdefault("keyboard_suggestions", True)
        super().__init__(**kwargs)
        with self.canvas.before:
            self._fill = Color(*SURFACE)
            self._rect = RoundedRectangle(radius=[self.radius])
            self._outline = Color(*BORDER)
            self._line = Line(width=1)
        self.bind(pos=self._redraw, size=self._redraw, radius=self._redraw,
                  focus=self._refocus)
        for prop in ("cursor_pos", "pos", "size", "focus", "_cursor_blink",
                     "line_height", "scroll_x", "scroll_y", "text"):
            self.bind(**{prop: self._place_caret})
        self._redraw()
        self._refocus()
        self._place_caret()

    def _update_graphics(self, *largs):
        # The text redraw clears the canvas. Put the caret back after it.
        super()._update_graphics(*largs)
        self._place_caret()

    def _place_caret(self, *_args):
        """Draw a thick bar where the next letter will go.

        Kivy 2.3 does not draw the text cursor at all, so this app draws
        its own. The bar shows while the box has focus and hides when
        the blinking turns it off.
        """
        after = self.canvas.after
        if getattr(self, "_caret", None) not in after.children:
            with after:
                self._caret_color = Color(*CARET)
                self._caret = RoundedRectangle(radius=[dp(1)])
        show = self.focus and not self._cursor_blink
        self._caret_color.rgba = CARET if show else (0, 0, 0, 0)
        cx, cy = self._cursor_visual_pos
        height = max(dp(14), self._cursor_visual_height)
        self._caret.pos = (cx, cy - height)
        self._caret.size = (dp(2), height)

    def _redraw(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._rect.radius = [self.radius]
        self._line.rounded_rectangle = (
            self.x, self.y, self.width, self.height, self.radius)

    def _refocus(self, *_args):
        self._outline.rgba = ACCENT if self.focus else BORDER
        if self.focus and platform == "android":
            # Let the keyboard open, then ask it for a normal text keyboard.
            # Call it twice, because some phones build the keyboard slowly.
            Clock.schedule_once(
                lambda *_a: ask_android_for_suggestions(), 0.4)
            Clock.schedule_once(
                lambda *_a: ask_android_for_suggestions(), 1.2)


class RoundedSpinner(Spinner):
    """A spinner drawn like a quiet button, so it fits the cards."""

    radius = NumericProperty(dp(14))

    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("color", TEXT)
        super().__init__(**kwargs)
        with self.canvas.before:
            self._fill = Color(*(QUIET if self.state != "down" else QUIET_DOWN))
            self._rect = RoundedRectangle(radius=[self.radius])
        self.bind(pos=self._redraw, size=self._redraw, radius=self._redraw,
                  state=self._repaint)
        self._redraw()
        self._repaint()

    def _redraw(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._rect.radius = [self.radius]

    def _repaint(self, *_args):
        self._fill.rgba = QUIET_DOWN if self.state == "down" else QUIET


class CircleCheck(Widget):
    """A round tick. Tap it to cross an activity out, tap again to bring it back.

    A circle instead of a square box, like the notes app on many phones.
    """

    active = BooleanProperty(False)
    disabled = BooleanProperty(False)
    radius = NumericProperty(dp(12))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._start = None
        with self.canvas:
            self._ring_color = Color(*BORDER)
            self._ring = Line(width=dp(2))
            self._dot_color = Color(0, 0, 0, 0)
            self._dot = Ellipse()
        self.bind(pos=self._redraw, size=self._redraw, radius=self._redraw,
                  active=self._redraw, disabled=self._redraw)
        self._redraw()

    def _redraw(self, *_args):
        r = self.radius
        cx, cy = self.center
        if self.active:
            ring, dot = ACCENT, ACCENT
        elif self.disabled:
            ring, dot = DISABLED_FG, (0, 0, 0, 0)
        else:
            ring, dot = BORDER, (0, 0, 0, 0)
        self._ring_color.rgba = ring
        self._ring.width = dp(2)
        self._ring.circle = (cx, cy, max(dp(4), r))
        inner = max(dp(2), r - dp(4))
        self._dot_color.rgba = dot
        self._dot.pos = (cx - inner, cy - inner)
        self._dot.size = (inner * 2, inner * 2)

    def on_touch_down(self, touch):
        # Only a short tap ticks it, so a drag still scrolls the list.
        self._start = touch.pos if self.collide_point(*touch.pos) else None
        return False

    def on_touch_up(self, touch):
        start, self._start = self._start, None
        if start is None or self.disabled:
            return False
        moved = abs(touch.pos[0] - start[0]) + abs(touch.pos[1] - start[1])
        if moved < dp(12) and self.collide_point(*touch.pos):
            self.active = not self.active
            return True
        return False


class TodoApp(App):
    """Thin screen code. All task rules live in todo_logic.TodoLists."""

    def build(self):
        self.store = TodoLists(default_data_path(self))
        self.category_filter = ""  # "" means all categories
        self.editing_id = None
        self._syncing = False  # True while we set spinner values ourself
        self.screen = "home"   # "home" shows the lists, "detail" one list

        Window.clearcolor = BACKGROUND

        self.root_layout = FloatLayout()
        self.home_box = BoxLayout(orientation="vertical", padding=dp(14),
                                  spacing=dp(10))
        self.detail_box = self._build_detail()

        # The round + button sits at the bottom right of the lists screen.
        self.fab = primary_button(
            "+", font_size=sp(32), bold=True, radius=dp(30),
            size_hint=(None, None), size=(dp(60), dp(60)),
            pos_hint={"right": 0.94, "y": 0.04},
        )
        self.fab.bind(on_press=lambda *_a: self.ask_new_list())

        self.show_home()
        return self.root_layout

    def _build_detail(self):
        """The screen of one list: its activities, the add box, the filters."""
        box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))

        # Top row: go back to the lists. List options live in the menu
        # that a long press on the title opens.
        top_row = BoxLayout(orientation="horizontal", spacing=dp(8),
                            size_hint_y=None, height=dp(44))
        back = quiet_button("‹ Lists", font_size=sp(14), size_hint_x=None,
                            width=dp(88), radius=dp(12))
        back.bind(on_press=lambda *_a: self.show_home())
        top_row.add_widget(back)
        hint = Label(
            text="Hold the title for list options", font_size=sp(12),
            color=FAINT, halign="right", valign="middle", size_hint_x=1,
        )
        hint.bind(size=lambda inst, s: setattr(inst, "text_size", s))
        top_row.add_widget(hint)
        box.add_widget(top_row)

        # List name, with the number of open activities as a small subtitle.
        header = BoxLayout(orientation="vertical", size_hint_y=None,
                           height=dp(56), spacing=dp(2))
        self.name_label = Label(
            text="", font_size=sp(26), bold=True, color=TEXT,
            halign="left", valign="middle", size_hint_y=None, height=dp(38),
        )
        self.name_label.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        # A long press on the title opens the menu of this list.
        self.name_label.bind(
            on_touch_down=lambda inst, t: self._press_start(inst, t),
            on_touch_up=self._on_title_touch)
        header.add_widget(self.name_label)
        self.subtitle = Label(
            text="", font_size=sp(14), color=MUTED,
            halign="left", valign="middle", size_hint_y=None, height=dp(16),
        )
        self.subtitle.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        header.add_widget(self.subtitle)
        box.add_widget(header)

        # Add card: many lines, so several activities can be typed at once.
        add_card = Card(orientation="vertical", padding=dp(10), spacing=dp(8),
                        size_hint_y=None, height=dp(176))
        self.text_input = RoundedInput(
            hint_text="One activity for each line.\n"
                      "Tap + to add only the line you are on.",
            multiline=True, size_hint_y=None, height=dp(96),
        )
        add_card.add_widget(self.text_input)

        action_row = BoxLayout(orientation="horizontal", spacing=dp(8),
                               size_hint_y=None, height=dp(46))
        # A plus sign, because the phone font has no ○ symbol.
        self.line_button = primary_button(
            "+", font_size=sp(26), bold=True, radius=dp(23),
            size_hint_x=None, width=dp(46),
        )
        self.line_button.bind(on_press=lambda *_a: self.mark_line_as_task())
        action_row.add_widget(self.line_button)

        self.category_input = RoundedInput(
            hint_text="Category", multiline=False, font_size=sp(15),
            size_hint_x=1, height=dp(46),
            padding=[dp(12), dp(11), dp(12), dp(11)],
        )
        action_row.add_widget(self.category_input)

        add_button = primary_button(
            "Add all", font_size=sp(16), bold=True,
            size_hint_x=None, width=dp(86), radius=dp(14),
        )
        add_button.bind(on_press=lambda *_a: self.add_task())
        action_row.add_widget(add_button)
        add_card.add_widget(action_row)
        box.add_widget(add_card)

        # Toolbar: counts, category filter, clear completed.
        toolbar = BoxLayout(orientation="horizontal", spacing=dp(8),
                            size_hint_y=None, height=dp(48))
        self.status_label = Label(
            text="", font_size=sp(14), halign="left", valign="middle",
            color=MUTED, size_hint_x=1,
        )
        self.status_label.bind(width=lambda inst, w: setattr(inst, "text_size", (w, inst.height)))
        toolbar.add_widget(self.status_label)

        self.filter_spinner = RoundedSpinner(
            text=ALL_CATEGORIES, font_size=sp(13), size_hint_x=None,
            width=dp(150), radius=dp(12),
        )
        self.filter_spinner.bind(text=self._on_filter_chosen)
        toolbar.add_widget(self.filter_spinner)

        self.clear_button = quiet_button(
            "Clear done", font_size=sp(13), size_hint_x=None,
            width=dp(104), radius=dp(12),
        )
        self.clear_button.bind(on_press=lambda *_a: self.ask_clear_completed())
        toolbar.add_widget(self.clear_button)
        box.add_widget(toolbar)

        # Scrollable list of activity cards. The user scrolls with a finger.
        self.task_list = GridLayout(cols=1, spacing=dp(8),
                                    size_hint_y=None, padding=(0, dp(2)))
        self.task_list.bind(minimum_height=self.task_list.setter("height"))
        scroll = ScrollView(size_hint=(1, 1), bar_width=dp(3),
                            bar_color=(0.75, 0.78, 0.84, 1))
        scroll.add_widget(self.task_list)
        box.add_widget(scroll)
        return box

    # --- moving between the lists screen and one list ---

    def show_home(self):
        """Show every list. Each list opens with a tap."""
        self.screen = "home"
        self.root_layout.clear_widgets()
        self.root_layout.add_widget(self.home_box)
        self.root_layout.add_widget(self.fab)
        self.refresh()

    def show_detail(self):
        """Show the activities of the open list."""
        self.screen = "detail"
        self.root_layout.clear_widgets()
        self.root_layout.add_widget(self.detail_box)
        self.refresh()

    def open_list(self, list_id):
        if self.store.set_active_list(list_id):
            self.editing_id = None
            self.category_filter = ""
            self.show_detail()

    def _draw_home(self):
        self.home_box.clear_widgets()

        header = BoxLayout(orientation="vertical", size_hint_y=None,
                           height=dp(58), spacing=dp(2))
        title = Label(
            text="Todo Lists", font_size=sp(28), bold=True, color=TEXT,
            halign="left", valign="middle", size_hint_y=None, height=dp(38),
        )
        title.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        header.add_widget(title)
        hint_text = ("Tap a list to open it. Hold it for options."
                     if self.store.lists()
                     else "Use the + button to add a new list")
        hint = Label(
            text=hint_text, font_size=sp(14), color=MUTED,
            halign="left", valign="middle", size_hint_y=None, height=dp(16),
        )
        hint.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        header.add_widget(hint)
        self.home_box.add_widget(header)

        grid = GridLayout(cols=1, spacing=dp(8), size_hint_y=None,
                          padding=(0, dp(2)))
        grid.bind(minimum_height=grid.setter("height"))
        scroll = ScrollView(size_hint=(1, 1), bar_width=dp(3),
                            bar_color=(0.75, 0.78, 0.84, 1))
        scroll.add_widget(grid)
        self.home_box.add_widget(scroll)

        for lst in self.store.lists():
            grid.add_widget(self._make_list_row(lst))
        # Room at the end, so the + button never covers a list.
        grid.add_widget(Widget(size_hint_y=None, height=dp(80)))

    def _make_list_row(self, lst):
        row = Card(orientation="horizontal", spacing=dp(8),
                   size_hint_y=None, height=dp(66),
                   padding=[dp(16), dp(8)], radius=dp(16))
        name = Label(text=lst["name"], font_size=sp(19), color=TEXT,
                     halign="left", valign="middle", size_hint_x=1)
        name.bind(size=lambda inst, s: setattr(inst, "text_size", s))
        row.add_widget(name)
        arrow = Label(text="›", font_size=sp(24), color=FAINT,
                      halign="right", valign="middle",
                      size_hint_x=None, width=dp(22))
        arrow.bind(size=lambda inst, s: setattr(inst, "text_size", s))
        row.add_widget(arrow)
        row.bind(on_touch_down=lambda inst, t: self._press_start(inst, t))
        row.bind(on_touch_up=partial(self._on_list_row_touch, lst["id"]))
        return row

    # --- taps and long presses ---

    def _press_start(self, widget, touch):
        """Remember where and when the finger landed on a row."""
        if widget.collide_point(*touch.pos):
            widget._press_pos = touch.pos
            widget._press_time = touch.time_update
        return False

    def _press_kind(self, widget, touch):
        """Return "tap", "hold" or None for the finger that just lifted.

        A short stay is a tap. A long stay is a hold (a long press).
        A big movement is a scroll, and it does nothing here.
        """
        start = getattr(widget, "_press_pos", None)
        started = getattr(widget, "_press_time", 0)
        widget._press_pos = None
        widget._press_time = 0
        if start is None or not widget.collide_point(*touch.pos):
            return None
        moved = abs(touch.pos[0] - start[0]) + abs(touch.pos[1] - start[1])
        if moved >= dp(12):
            return None
        if touch.time_update - started >= HOLD_SECONDS:
            return "hold"
        return "tap"

    def _on_list_row_touch(self, list_id, card, touch):
        """A tap opens the list. A long press opens the menu of the list."""
        kind = self._press_kind(card, touch)
        if kind == "hold":
            self.show_list_menu(list_id)
            return True
        if kind == "tap":
            self.open_list(list_id)
            return True
        return False

    def _on_task_row_touch(self, task_id, card, touch):
        """A long press on an activity opens its menu. A tap does nothing."""
        if self._press_kind(card, touch) == "hold":
            self.show_task_menu(task_id)
            return True
        return False

    def _on_title_touch(self, label, touch):
        """A long press on the list title opens the menu of the list."""
        if self._press_kind(label, touch) == "hold":
            self.show_list_menu(self.store.active_list_id())
            return True
        return False

    # --- task actions: call the logic, then redraw ---

    def _lines_of_input(self):
        """The text box holds one activity per line. Return the lines."""
        return self.text_input.text.split("\n")

    def mark_line_as_task(self):
        """Add the line where the cursor is as one activity, then remove it."""
        lines = self._lines_of_input()
        _col, row = self.text_input.cursor
        if row < 0 or row >= len(lines):
            return
        text = lines[row].strip()
        if not text:
            return
        if self.store.add_task(text, self.category_input.text) is None:
            return
        del lines[row]
        self.text_input.text = "\n".join(lines)
        self.text_input.cursor = (0, min(row, max(0, len(lines) - 1)))
        self.refresh()

    def add_task(self):
        """Add every non-empty line as an activity."""
        added = 0
        for line in self._lines_of_input():
            if self.store.add_task(line, self.category_input.text) is not None:
                added += 1
        if added:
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
            self.show_detail()

    def rename_list_by_id(self, list_id, name):
        if self.store.rename_list(list_id, name):
            self.refresh()

    def delete_list_by_id(self, list_id):
        if not self.store.delete_list(list_id):
            return
        self.editing_id = None
        self.category_filter = ""
        if self.screen == "detail":
            self.show_home()
        else:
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

    def ask_rename_list(self, list_id, current_name):
        self._ask_text(
            "Rename list", "New name for this list:", current_name or "",
            partial(self.rename_list_by_id, list_id),
        )

    def ask_delete_list(self, list_id, name):
        if len(self.store.lists()) <= 1:
            self._show_message("Delete list", "You need at least one list.")
            return
        self._ask_confirm(
            "Delete list",
            f'Delete the list "{name}" and all its activities?',
            "Delete", partial(self.delete_list_by_id, list_id),
        )

    # --- the menu that a long press opens ---

    def show_list_menu(self, list_id):
        """Show the actions of one list: open, rename, delete."""
        name = self._list_name(list_id)
        self._show_actions(
            name or "List",
            [("Open", partial(self.open_list, list_id)),
             ("Rename", partial(self.ask_rename_list, list_id, name)),
             ("Delete", partial(self.ask_delete_list, list_id, name))],
        )

    def show_task_menu(self, task_id):
        """Show the actions of one activity: edit, delete."""
        text = self._task_text(task_id)
        title = text if len(text) <= 24 else text[:24] + "..."
        self._show_actions(
            title or "Activity",
            [("Edit", partial(self.start_edit, task_id)),
             ("Delete", partial(self.delete_task, task_id))],
        )

    def _show_actions(self, title, actions):
        """A small menu: one tall button for each action."""
        box = BoxLayout(orientation="vertical", padding=dp(6), spacing=dp(8))
        popup = self._make_popup(
            title, box, dp(66) + len(actions) * (dp(48) + dp(8)))
        for text, action in actions:
            button = quiet_button(text, font_size=sp(16), radius=dp(12),
                                  size_hint_y=None, height=dp(48))
            button.bind(on_press=partial(self._run_action, popup, action))
            box.add_widget(button)
        popup.open()

    def _run_action(self, popup, action, *_args):
        popup.dismiss()
        action()

    def _list_name(self, list_id):
        for lst in self.store.lists():
            if lst["id"] == list_id:
                return lst["name"]
        return ""

    def _task_text(self, task_id):
        for task in self.store.tasks():
            if task["id"] == task_id:
                return task["text"]
        return ""

    def ask_clear_completed(self):
        self._ask_confirm(
            "Clear completed",
            "Remove all completed activities from this list?",
            "Clear", self.clear_completed_tasks,
        )

    def _ask_text(self, title, prompt, initial, on_save):
        box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(12))
        box.add_widget(Label(text=prompt, font_size=sp(16), color=TEXT,
                             size_hint_y=None, height=dp(30), halign="left",
                             text_size=(None, None)))
        text_input = RoundedInput(
            text=initial, multiline=False, size_hint_y=None, height=dp(44),
            font_size=sp(17), padding=[dp(14), dp(10), dp(14), dp(10)],
        )
        box.add_widget(text_input)
        row = self._button_row()
        popup = self._make_popup(title, box, dp(230))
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
        box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(12))
        box.add_widget(Label(text=message, font_size=sp(16), color=TEXT,
                             halign="left", valign="middle", size_hint=(1, 1)))
        row = self._button_row(confirm_text)
        popup = self._make_popup(title, box, dp(210))
        row.children[1].bind(
            on_press=lambda *_a: (on_confirm(), popup.dismiss()))
        row.children[0].bind(on_press=lambda *_a: popup.dismiss())  # Cancel
        popup.open()

    def _show_message(self, title, message):
        box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(12))
        box.add_widget(Label(text=message, font_size=sp(16), color=TEXT,
                             halign="left", valign="middle", size_hint=(1, 1)))
        row = self._button_row("OK")
        popup = self._make_popup(title, box, dp(190))
        # Only one button here, so it is the first (and only) child.
        row.children[0].bind(on_press=lambda *_a: popup.dismiss())
        popup.open()

    def _make_popup(self, title, content, height):
        """A popup that matches the cards: white, rounded, dark title."""
        popup = Popup(title=title, content=content, size_hint=(0.92, None),
                      height=height, title_size=sp(18), title_color=TEXT,
                      title_align="left", separator_color=ACCENT,
                      background_color=(0, 0, 0, 0))
        with popup.canvas.before:
            Color(*SURFACE)
            bg = RoundedRectangle(radius=[dp(18)])
        popup.bind(pos=lambda inst, pos: setattr(bg, "pos", pos),
                   size=lambda inst, size: setattr(bg, "size", size))
        bg.pos = popup.pos
        bg.size = popup.size
        return popup

    def _button_row(self, save_text="Save"):
        """Cancel on the left, the main button on the right. Tall buttons."""
        row = BoxLayout(orientation="horizontal", spacing=dp(8),
                        size_hint_y=None, height=BUTTON_HEIGHT)
        # Children come back in reverse order in Kivy, so add Save first
        # to keep children[0] = Cancel and children[1] = Save/confirm.
        save_button = primary_button(save_text, font_size=sp(16), radius=dp(12))
        cancel_button = quiet_button("Cancel", font_size=sp(16), radius=dp(12))
        row.add_widget(save_button)
        row.add_widget(cancel_button)
        return row

    # --- spinner events ---

    def _on_filter_chosen(self, _spinner, text):
        if self._syncing:
            return
        self.category_filter = "" if text == ALL_CATEGORIES else text
        self.refresh()

    def _on_check_changed(self, task_id, _checkbox, _active):
        self.toggle_task(task_id)

    # --- drawing ---

    def refresh(self):
        if self.screen == "home":
            self._draw_home()
            return

        self._syncing = True
        try:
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

        self.name_label.text = self.store.active_list()["name"]
        counts = self.store.counts()
        word = "activity" if counts["total"] == 1 else "activities"
        self.subtitle.text = (
            f"{counts['remaining']} left to do  ·  {counts['total']} {word}"
        )
        self.status_label.text = f"{counts['done']} of {counts['total']} done"
        self.clear_button.disabled = counts["done"] == 0

        self.task_list.clear_widgets()
        visible = self.store.tasks(self.category_filter or None)
        if not visible:
            if counts["total"] == 0:
                message = "No activities yet.\nType one above and press Add."
            else:
                message = "No activities match this filter."
            empty = Card(size_hint_y=None, height=dp(140), padding=dp(16),
                         fill=(1, 1, 1, 1), outline=BORDER, radius=dp(16))
            empty.add_widget(Label(
                text=message, font_size=sp(16), halign="center",
                valign="middle", color=FAINT,
            ))
            self.task_list.add_widget(empty)
            return
        for task in visible:
            self.task_list.add_widget(self._make_row(task))

    def _make_row(self, task):
        if self.editing_id == task["id"]:
            return self._make_edit_row(task)

        row = Card(orientation="horizontal", spacing=dp(8),
                   size_hint_y=None, height=ROW_HEIGHT, padding=[dp(10), dp(8)],
                   radius=dp(16),
                   fill=(0.988, 0.988, 0.996, 1) if task["done"] else SURFACE)

        # A big round tick. Tap it to cross the activity out.
        checkbox = CircleCheck(active=task["done"], size_hint_x=None,
                               width=dp(44), radius=dp(11))
        checkbox.bind(active=partial(self._on_check_changed, task["id"]))
        row.add_widget(checkbox)

        # [s]...[/s] crosses the text out. The category sits below it.
        text = escape_markup(task["text"])
        if task["done"]:
            text = f"[s]{text}[/s]"
        if task["category"]:
            text += (
                f"\n[color=#8C93A3][size=13]"
                f"{escape_markup(task['category'])}[/size][/color]"
            )
        label = Label(
            text=text, markup=True, font_size=sp(18),
            halign="left", valign="middle", size_hint=(1, 1),
            color=MUTED if task["done"] else TEXT,
        )
        # Keep the text inside the label width, so it wraps on a phone.
        label.bind(width=lambda inst, w: setattr(inst, "text_size", (w, inst.height)))
        row.add_widget(label)

        # A tap on the round tick crosses the activity out. A long press
        # on the row opens the menu for edit and delete.
        row.bind(on_touch_down=lambda inst, t: self._press_start(inst, t))
        row.bind(on_touch_up=partial(self._on_task_row_touch, task["id"]))

        row._checkbox = checkbox  # kept for checks and tests
        return row

    def _make_edit_row(self, task):
        row = Card(orientation="horizontal", spacing=dp(8),
                   size_hint_y=None, height=ROW_HEIGHT, padding=[dp(10), dp(8)],
                   radius=dp(16), outline=ACCENT)

        checkbox = CircleCheck(active=task["done"], size_hint_x=None,
                               width=dp(44), radius=dp(11), disabled=True)
        row.add_widget(checkbox)

        edit_input = RoundedInput(
            text=task["text"], multiline=False, font_size=sp(18),
            size_hint_x=1, height=INPUT_HEIGHT, padding=[dp(12), dp(14), dp(12), dp(14)],
        )
        edit_input.bind(on_text_validate=partial(
            lambda _i, tid=task["id"], inp=edit_input: self.save_edit(tid, inp.text)))
        row.add_widget(edit_input)

        save_button = primary_button("Save", font_size=sp(13),
                                     size_hint_x=None, width=dp(64), radius=dp(11))
        save_button.bind(on_press=partial(
            lambda _b, tid=task["id"], inp=edit_input: self.save_edit(tid, inp.text)))
        row.add_widget(save_button)

        cancel_button = quiet_button("Cancel", font_size=sp(13),
                                     size_hint_x=None, width=dp(72), radius=dp(11))
        cancel_button.bind(on_press=lambda *_a: self.cancel_edit())
        row.add_widget(cancel_button)

        row._checkbox = checkbox
        row._edit_input = edit_input
        return row


if __name__ == "__main__":
    TodoApp().run()