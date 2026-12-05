# Gõ Việt

Gõ Việt is an early Vietnamese Telex input method for Ubuntu GNOME. It uses an
IBus engine and includes a small GTK4 settings window. It does not use Fcitx.

## Features

- Telex composition, including flexible tone and shape-key placement.
- Syllable-structure checks restore invalid conversions without consulting an
  English word list.
- `Ctrl + Alt + V` toggles Vietnamese input on and off. `Ctrl + Shift + V` is
  left available for paste.
- Terminal fields identified by IBus are kept in English.
- The engine updates text directly in clients that support IBus surrounding-text
  deletion. Other clients use IBus preedit composition.
- Optional next-word suggestions learn adjacent word pairs locally and accept
  suggestions with Tab.

Examples: `laji` → `lại`, `khonog` → `không`, `luoiwf` → `lười`,
`dduocwj` → `được`. Repeating a tone or shape key cancels it, e.g. `coss` →
`cos`, `aaa` → `aa`. Ordinary text such as `internet` and `readme` stays
literal.

## Requirements

- Ubuntu GNOME with IBus
- Python 3, PyGObject, GTK 4, and IBus introspection bindings

Install the Ubuntu dependencies:

```sh
sudo apt update
sudo apt install ibus python3-gi gir1.2-gtk-4.0 gir1.2-ibus-1.0
```

## Install without cloning

Install the Ubuntu dependencies above, then paste this block into Terminal.
It downloads the latest source release to a temporary directory, runs the
current-user installer, and removes the temporary files:

```sh
set -eu
tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT
curl -fL https://github.com/phuocloi0502/go-viet/releases/latest/download/go-viet.tar.gz -o "$tmp_dir/go-viet.tar.gz"
tar -xzf "$tmp_dir/go-viet.tar.gz" -C "$tmp_dir"
"$tmp_dir/go-viet/install.sh"
```

The installer places Gõ Việt in the current user's data directory and adds a
user-level IBus component. It does not change the desktop's input framework.
Log out and back in so IBus loads the component path. Then open **Settings →
Keyboard → Input Sources**, add **Vietnamese → Gõ Việt (Telex)**, and select it
with the GNOME input-source menu or `Super + Space`.

Open the settings window from the app grid or run `goviet`.

## Personal next-word suggestions

Suggestions are enabled by default. To teach Gõ Việt a phrase, type it normally
and finish the words with spaces. After it learns `phát triển`, typing `phát`
again shows `triển` as a gray suggestion where the app supports inline preedit;
other apps may show an IBus candidate popup. Press **Tab** to accept the
suggestion and continue after a space. Typing another key leaves the text as-is
and dismisses the suggestion.

The learned word pairs stay in the current user's Gõ Việt data directory. The
engine does not learn in terminal, password, PIN, URL, email, phone, or numeric
fields. Turn suggestions off or clear learned pairs in the Gõ Việt settings
window.

If you cloned or downloaded the source archive manually, run `./install.sh`
from its top-level directory instead.

## Check the installed version

The settings window shows the version at the bottom. To print the installed
IBus component version in Terminal, run:

```sh
grep -Eo '[0-9]+\.[0-9]+\.[0-9]+' "$HOME/.local/share/ibus/component/goviet.xml"
```

## Update an existing installation

To update Gõ Việt on this computer or another computer, run the same
**Install without cloning** command again. It downloads the latest published
GitHub release and replaces the current user's installed application files.
Your Gõ Việt settings are kept. After installation, restart IBus:

```sh
ibus restart
```

If the input method does not appear after restarting IBus, log out and back in,
then select **Gõ Việt (Telex)** again under **Settings → Keyboard → Input
Sources**. The update command installs the latest *published* release; changes
that exist only in the source checkout are not available to other computers
until a new GitHub release is published.

## Uninstall

The current-user installer can be removed with:

```sh
rm -rf "$HOME/.local/share/goviet"
rm -f "$HOME/.local/share/ibus/component/goviet.xml"
rm -f "$HOME/.local/share/applications/vn.goviet.InputMethod.desktop"
rm -f "$HOME/.local/bin/goviet"
rm -f "$HOME/.config/environment.d/10-goviet-ibus.conf"
```

After uninstalling, log out and back in. If you use custom XDG data or config
directories, remove the corresponding files from those locations instead.

## Development

Run the settings window from the checkout with:

```sh
/usr/bin/python3 -m vietkey.app
```

Main files:

- `vietkey/composer.py` — Telex composition rules
- `vietkey/ibus_engine.py` — IBus and GNOME integration
- `vietkey/settings.py` — saved user preferences
- `vietkey/app.py` — GTK4 settings window

This is an early MVP. VNI and Debian package/PPA distribution are not included
yet. Behavior may vary in applications with limited IBus support.
