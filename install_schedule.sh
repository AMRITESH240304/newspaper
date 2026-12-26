#!/bin/sh
# Install (or refresh) the daily 9 AM launchd job for this folder.
set -eu
dir=$(cd "$(dirname "$0")" && pwd)
uv=$(command -v uv)
label=com.newspaper.daily
plist="$HOME/Library/LaunchAgents/$label.plist"
mkdir -p "$HOME/Library/LaunchAgents" "$dir/logs"
cat > "$plist" <<XML
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key><array>
    <string>$uv</string><string>run</string><string>--no-dev</string><string>newspaper.py</string>
  </array>
  <key>WorkingDirectory</key><string>$dir</string>
  <key>StartCalendarInterval</key><dict>
    <key>Hour</key><integer>9</integer><key>Minute</key><integer>0</integer>
  </dict>
  <key>StandardOutPath</key><string>$dir/logs/newspaper.log</string>
  <key>StandardErrorPath</key><string>$dir/logs/newspaper.log</string>
</dict></plist>
XML
plutil -lint "$plist"
launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$plist"
echo "Scheduled daily at 9:00. Remove with: launchctl bootout gui/$(id -u)/$label && rm '$plist'"
