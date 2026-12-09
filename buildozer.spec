# Buildozer spec file. See README.md for the build commands.
# Docs: https://buildozer.readthedocs.io

[app]

# App name shown on the phone.
title = Todo List

# App id. Format: domain.name
# "org.example" is a placeholder domain. Change it if you publish the app.
package.name = todolist
package.domain = org.example

source.dir = .
source.include_exts = py,json,kv,png,jpg
source.exclude_exts = spec.md, pem, crt, key
source.exclude_dirs = .git, __pycache__, bin, .buildozer

version = 1.0
requirements = python3,kivy==2.3.1
orientation = portrait
fullscreen = 0

# No permissions are needed. Tasks stay in the app's own folder.
android.permissions =

# API 33 and NDK 25c are a tested pair for Kivy 2.3.1 / Buildozer 1.6.
android.api = 33
android.minapi = 21
android.ndk_version = 25c
android.arch = arm64-v8a, armeabi-v7a
android.sdk_path =
android.ndk_path =
android.accept_sdk_license = True

# Build a debug APK for your own phone (not for a store).
# release.mode = debug

[buildozer]

# Use the current folder. Log level 2 shows useful build output.
log_level = 2
warn_on_root = 1
