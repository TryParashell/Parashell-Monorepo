# Parashell FreeCAD Plugin

AI assistant for FreeCAD. Embeds the Parashell web UI directly in the sidebar using QtWebEngine.

## Prerequisites

- FreeCAD 1.1+ (with PySide6 / Qt6 / Python 3.11+)
- Internet connection (first launch downloads QtWebEngine binaries ~180MB, one-time)

## Setup

1. Copy this `plugin/` folder into your FreeCAD Mod directory:

- Windows: `%APPDATA%/FreeCAD/Mod/Parashell/`
- Linux: `~/.local/share/FreeCAD/Mod/Parashell/`
- macOS: `~/Library/Application Support/FreeCAD/Mod/Parashell/`

2. Restart FreeCAD.

On first launch, the plugin downloads the QtWebEngine binaries from Anaconda's package repository (matching your platform) and extracts them into the plugin folder. This is a one-time ~180MB download. After that, the sidebar loads instantly.

## Configuration

Set the `PARASHELL_URL` environment variable to override the default hosted URL.

## Chat Storage

Chat history and attachments are stored in the browser's IndexedDB within the QtWebEngine profile. Data persists across sessions.

## Architecture

The plugin downloads prebuilt QtWebEngine C++ binaries from Anaconda's conda package repository and loads them at runtime. This avoids conflicts with FreeCAD's bundled Qt since the binaries are ABI-compatible. The web view is a native QWebEngineView widget embedded directly in a QDockWidget — no external browser process.
