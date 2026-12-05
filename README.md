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
- Optional next-word suggestions combine a generated Vietnamese starter list
  with personal preferences; suggestions are looked up locally and accepted
  with Tab.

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

## AI next-word suggestions

Local suggestions are enabled by default. A fresh install can create a general
starter list of 1,000 Vietnamese word pairs using GPT-6 Luna. Configure the key
with a hidden prompt (it is never echoed):

```sh
goviet-ai configure
```

The command saves the key in `~/.config/goviet/.env` with mode `0600`, then asks
whether to create the starter list. You can also run `goviet-ai seed --count 1000`
later. The list is stored in the local learning database and is not
regenerated on each launch.

To let the AI refine your personal suggestions, open Gõ Việt and turn on
**Học gợi ý bằng AI**. After completed-word input events, Gõ Việt collects
repeated or Tab-accepted pairs locally. Once 20 eligible pair observations are
queued, a background worker sends one batch with pair counts to GPT-6 Luna.
There is no periodic timer and no request for each key or word; if you stop
typing before the threshold, the data stays local. The API may discard unlikely
or malformed pairs; accepted suggestions receive more weight. This setting is
off until you enable it. Gõ Việt only looks up suggestions in the local database
while typing, so it does not wait for an API response.

To remove the saved API key, run `goviet-ai remove-key`. To inspect the local
state without showing the key, run `goviet-ai status`. The current API pricing
is listed on [OpenAI's pricing page](https://developers.openai.com/api/docs/pricing).
In the Gõ Việt window, choose **Xem cặp từ** to inspect pending pairs, the
personal AI profile, the shared starter list, and the **Chi phí** tab. Gõ Việt
records token usage and estimates cost for API calls made after this version;
the total is broken down into seed generation and personal profile updates.
The app displays estimates in VND using the Vietcombank selling rate of
26,280 VND/USD from 04/12/2026; the card issuer's conversion may differ. See
the [Vietcombank exchange-rate table](https://www.vietcombank.com.vn/KHCN/Cong-cu-tien-ich/Ty-gia).
The estimate uses GPT-6 Luna standard rates from
[OpenAI's pricing page](https://developers.openai.com/api/docs/pricing). For
the exact billed amount, open [OpenAI Usage](https://platform.openai.com/usage).
The earlier seed-generation calls did not save token usage, so Gõ Việt cannot
reconstruct their exact cost.

Press **Tab** to accept a suggestion. Typing another key leaves the text as-is
and dismisses the suggestion. The seed list and learned preferences stay on
this computer. The engine does not learn in terminal, password, PIN, URL, email,
phone, or numeric fields. Turn suggestions off or clear learned data in the
Gõ Việt settings window.

The key can also be provided as `OPENAI_API_KEY` in the process environment.
Never commit or share the key. The optional AI feature requires internet access
and an OpenAI API account with billing enabled.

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
- `vietkey/ai.py` — GPT-6 Luna seed generation and batched profile filtering
- `vietkey/settings.py` — saved user preferences
- `vietkey/app.py` — GTK4 settings window

This is an early MVP. VNI and Debian package/PPA distribution are not included
yet. Behavior may vary in applications with limited IBus support.
