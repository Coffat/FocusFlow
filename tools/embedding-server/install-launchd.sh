#!/bin/sh
# Install (or remove) a macOS LaunchAgent that starts the local EmbeddingGemma API at login
# and restarts it if it crashes.
#
#   tools/embedding-server/install-launchd.sh            # install + start
#   tools/embedding-server/install-launchd.sh uninstall  # stop + remove
set -e

LABEL="com.focusflow.embedding-server"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/focusflow-embedding-server.log"
DOMAIN="gui/$(id -u)"
REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
# launchd jobs may not read TCC-protected folders (~/Documents, ~/Desktop, ~/Downloads), so the
# server runs from a copy outside them. Re-run this script after changing server.py/pyproject.
SERVER_DIR="$HOME/.local/share/focusflow/embedding-server"
UV_BIN="$(command -v uv || true)"

if [ "${1:-}" = "uninstall" ]; then
  launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
  rm -f "$PLIST"
  rm -rf "$SERVER_DIR"
  echo "Removed $LABEL"
  exit 0
fi

if [ -z "$UV_BIN" ]; then
  echo "uv not found on PATH; install it first (brew install uv)." >&2
  exit 1
fi

mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs" "$SERVER_DIR"
for f in server.py pyproject.toml uv.lock run.sh; do
  cp "$REPO_DIR/$f" "$SERVER_DIR/$f"
done
chmod +x "$SERVER_DIR/run.sh"
(cd "$SERVER_DIR" && "$UV_BIN" sync --python 3.12 --no-dev --frozen >/dev/null)
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/sh</string>
    <string>$SERVER_DIR/run.sh</string>
  </array>
  <key>WorkingDirectory</key><string>$SERVER_DIR</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>$(dirname "$UV_BIN"):/usr/local/bin:/usr/bin:/bin</string>
    <key>HOME</key><string>$HOME</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
  <key>ProcessType</key><string>Background</string>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
EOF
plutil -lint "$PLIST" >/dev/null

launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
launchctl bootstrap "$DOMAIN" "$PLIST"
echo "Installed $LABEL (logs: $LOG)"
