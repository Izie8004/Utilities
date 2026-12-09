# Todo Lists

A small todo list app. It works on a computer and on an Android phone.

## What it does

- Type a task and press **Add** (or press Enter).
- Add a category with the task, like `Home` or `Phone`. It is optional.
- Tick the box next to a task to cross it out. Tick it again to bring it back.
- Press **Edit** to change a task in place. Press **Save** when done, or **Cancel**.
- Press **Delete** to remove a task.
- Filter the list by category with the filter menu.
- Press **Clear done** to remove all crossed-out tasks at once.
- Use many named lists. **New** makes a list. **Rename** changes its name.
  **Delete list** removes the open list. The last list cannot be deleted.
- Tasks stay saved between runs in a JSON file.

## Files

| File | What it is |
|---|---|
| `main.py` | The Kivy app (main app, for Android and desktop) |
| `todo_logic.py` | All task and list rules, no screen code |
| `test_todo_logic.py` | Tests for the logic |
| `todo_app_tkinter.py` | The first version, Tkinter, for the desktop |
| `buildozer.spec` | Android APK build settings |
| `.github/workflows/build-apk.yml` | Builds an APK on GitHub, if you want that route |

On a phone, big touch buttons are used: rows are tall,
the checkbox and buttons are wide, and the list scrolls with a finger.

## Try it on your computer now

Kivy is needed. If you do not have it yet:

```
pip install kivy==2.3.1
```

Then:

```
python main.py
```

On the computer, tasks are saved in `todos.json` next to `main.py`.
The first time the Kivy app opens, it brings over any tasks from the
old Tkinter file `tasks.json`, if that file is there.

The old Tkinter version still runs, but it reads and writes `tasks.json`,
not `todos.json`:

```
python todo_app_tkinter.py
```

## Run the tests

```
python -m unittest -v
```

## Get an APK on your Android phone

Buildozer does not run on Windows. Use WSL on Windows, a Linux computer,
or GitHub Actions. You do not need a Google Play account for a debug APK
on your own phone.

### Route A: WSL on Windows (uses Linux inside Windows)

1. Open PowerShell and install Ubuntu once:

   ```
   wsl --install -d Ubuntu
   ```

   Restart if Windows asks you to. Open the **Ubuntu** app after that.

2. In Ubuntu, install the tools. This downloads about 1–2 GB on the
   first build (Android SDK, NDK and toolchains included).

   ```
   sudo apt update
   sudo apt install -y python3-pip python3-venv make zip unzip git openjdk-17-jdk
   pip3 install --break-system-packages buildozer cython==0.29.33
   ```

3. Go to the project folder. In WSL the Windows folder is under `/mnt/c/…`,
   for example:

   ```
   cd /mnt/c/Users/Israel/.config/freebuff-desktop/local-projects/8781f5b1-be06-4541-a0b6-f454f5ecbaf0
   ```

4. Build the APK:

   ```
   buildozer android debug
   ```

   The first build is slow. It does all the big downloads itself.

5. The APK is at `bin/todolist-1.0-arm64-v8a-debug.apk` (name can vary).
   Copy it to your phone (USB cable, or send it to yourself), tap it,
   and allow "Install unknown apps" for your file manager or browser
   when Android asks. Then open **Todo List**.

### Route B: GitHub Actions (no install on your computer)

1. Put this project folder in a GitHub repo (public or private).
2. Open the repo page, go to **Actions**, pick **Build Android APK**,
   press **Run workflow**.
3. Wait for the green tick, open that run, and download
   `todo-list-apk` under **Artifacts**. Unzip it to get the `.apk`.
4. Send the APK to your phone and tap it, as in step 5 of Route A.

## Notes

- Package name in `buildozer.spec` is `org.example.todolist`. That is a
  placeholder. Change it before you publish the app anywhere.
- On Android, tasks are saved in the app's own folder
  (`user_data_dir`), not next to the script. Uninstalling the app
  deletes them.
- The debug APK is for your own phone. A store release needs a signed
  release build, which is a later step.
- No Capacitor is used. The Android app is the Kivy app, built with
  Buildozer.
