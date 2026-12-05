#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_DIR="$DATA_DIR/goviet"
IBUS_DIR="$DATA_DIR/ibus/component"
BIN_DIR="$HOME/.local/bin"
APP_LAUNCHER="$DATA_DIR/applications/vn.goviet.InputMethod.desktop"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
ENV_DIR="$CONFIG_DIR/environment.d"
ENV_FILE="$ENV_DIR/10-goviet-ibus.conf"
SYSTEM_IBUS_DIR="/usr/share/ibus/component"
PYTHON="/usr/bin/python3"

if [[ ! -x "$PYTHON" ]]; then
  echo "Gõ Việt requires /usr/bin/python3." >&2
  exit 1
fi

mkdir -p "$APP_DIR" "$IBUS_DIR" "$BIN_DIR" "$DATA_DIR/applications"
mkdir -p "$CONFIG_DIR/goviet"
chmod 700 "$CONFIG_DIR/goviet"
if [[ ! -e "$CONFIG_DIR/goviet/.env" ]]; then
  printf '# Configure securely with goviet-ai configure\nOPENAI_API_KEY=\n' > "$CONFIG_DIR/goviet/.env"
  chmod 600 "$CONFIG_DIR/goviet/.env"
fi
rm -rf "$APP_DIR/vietkey"
cp -R "$SOURCE_DIR/vietkey" "$APP_DIR/vietkey"

cat > "$APP_DIR/run-engine" <<EOF
#!/usr/bin/env bash
exec "$PYTHON" "$APP_DIR/vietkey/ibus_engine.py"
EOF
chmod +x "$APP_DIR/run-engine"

cat > "$APP_DIR/run-app" <<EOF
#!/usr/bin/env bash
exec "$PYTHON" "$APP_DIR/vietkey/app.py" "\$@"
EOF
chmod +x "$APP_DIR/run-app"

cat > "$IBUS_DIR/goviet.xml" <<EOF
<?xml version="1.0" encoding="utf-8"?>
<component>
  <name>vn.goviet.InputMethod</name>
  <description>Gõ Việt input method</description>
  <exec>$APP_DIR/run-engine</exec>
  <version>0.3.10</version>
  <author>Gõ Việt</author>
  <license>MIT</license>
  <engines>
    <engine>
      <name>goviet-telex</name>
      <longname>Gõ Việt (Telex)</longname>
      <description>Vietnamese Telex input method</description>
      <language>vi</language>
      <license>MIT</license>
      <author>Gõ Việt</author>
      <icon>input-keyboard</icon>
      <rank>80</rank>
    </engine>
  </engines>
</component>
EOF

# IBus scans /usr/share/ibus/component by default, not XDG_DATA_HOME.
# Keep the system path in the list so built-in engines remain available.
mkdir -p "$ENV_DIR"
printf 'IBUS_COMPONENT_PATH=%s:%s\n' "$IBUS_DIR" "$SYSTEM_IBUS_DIR" > "$ENV_FILE"
IBUS_COMPONENT_PATH="$IBUS_DIR:$SYSTEM_IBUS_DIR" ibus write-cache

cat > "$APP_LAUNCHER" <<EOF
[Desktop Entry]
Type=Application
Name=Gõ Việt
Comment=Vietnamese input method settings
Exec=$APP_DIR/run-app
Icon=input-keyboard
Terminal=false
Categories=Utility;Accessibility;
StartupWMClass=vn.goviet.InputMethod
EOF

cat > "$BIN_DIR/goviet" <<EOF
#!/usr/bin/env bash
exec "$APP_DIR/run-app" "\$@"
EOF
chmod +x "$BIN_DIR/goviet"

cat > "$BIN_DIR/goviet-ai" <<EOF
#!/usr/bin/env bash
PYTHONPATH="$APP_DIR" exec "$PYTHON" -m vietkey.ai_cli "\$@"
EOF
chmod +x "$BIN_DIR/goviet-ai"

echo "Installed Gõ Việt for the current user."
echo "Open it from the app grid. Select ‘Gõ Việt (Telex)’ in GNOME input sources when using IBus."
echo "Log out and back in so IBus loads the current-user engine directory."
echo "The installer did not change your active input framework."
echo "Configure optional AI suggestions with: goviet-ai configure"
