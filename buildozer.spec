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

# Use the finished v2026.05.09 release of python-for-android.
# Do not use master. Master needs build-tools 38.0.0rc1. That file does not exist yet.
# Build-tools means the Android build tools.
p4a.branch = v2026.05.09

# API 36, NDK 28c and min API 24 are the defaults for this release.
# API means the Android version level. NDK is the Android code kit.
android.api = 36
android.minapi = 24
android.ndk = 28c
android.archs = arm64-v8a, armeabi-v7a
android.sdk_path =
android.ndk_path =
android.accept_sdk_license = True

# Buildozer 1.6 turns the test version 38.0.0-rc1 into 38.0.0rc1.
# sdkmanager cannot find that name. So the build stops.
# sdkmanager is the Android tool manager. rc1 means a test version.
# The GitHub workflow installs stable build-tools 35.0.0 first.
# skip_update stops Buildozer from upgrading to the broken test version.
android.skip_update = True

# Build a debug APK for your own phone (not for a store).
# release.mode = debug

[buildozer]

# Use the current folder. Log level 2 shows useful build output.
log_level = 2
warn_on_root = 1
