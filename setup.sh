#!/bin/bash
# setup.sh - タスク管理ツール セットアップスクリプト
# 使い方: bash setup.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLIST_LABEL="com.selvision.taskremind"
PLIST_PATH="$HOME/Library/LaunchAgents/${PLIST_LABEL}.plist"
LOG_DIR="$SCRIPT_DIR/logs"

echo ""
echo "  🔧 タスク管理ツール セットアップ開始"
echo "  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# ── Python3チェック ──────────────────────────────
PYTHON_PATH="$(which python3 2>/dev/null || true)"
if [ -z "$PYTHON_PATH" ]; then
    echo "  ❌ Python3 が見つかりません。"
    echo "     インストール: brew install python3"
    exit 1
fi
PYTHON_VERSION="$("$PYTHON_PATH" --version 2>&1)"
echo "  ✅ Python3 確認: $PYTHON_VERSION"
echo "     パス: $PYTHON_PATH"

# ── ディレクトリ作成 ──────────────────────────────
mkdir -p "$LOG_DIR"
mkdir -p "$HOME/Library/LaunchAgents"
echo "  ✅ ログディレクトリ作成: $LOG_DIR"

# ── 実行権限付与 ─────────────────────────────────
chmod +x "$SCRIPT_DIR/task.py"
echo "  ✅ task.py に実行権限を付与"

# ── launchd plist 生成 ───────────────────────────
cat > "$PLIST_PATH" << PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>${PLIST_LABEL}</string>

    <key>ProgramArguments</key>
    <array>
        <string>${PYTHON_PATH}</string>
        <string>${SCRIPT_DIR}/task.py</string>
        <string>remind</string>
    </array>

    <!-- 毎朝 8:00 に実行 -->
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>8</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>

    <key>StandardOutPath</key>
    <string>${LOG_DIR}/remind.log</string>
    <key>StandardErrorPath</key>
    <string>${LOG_DIR}/remind_error.log</string>

    <!-- ログイン時には自動実行しない -->
    <key>RunAtLoad</key>
    <false/>
</dict>
</plist>
PLIST

echo "  ✅ launchd plist を生成:"
echo "     $PLIST_PATH"

# ── launchd に登録 ───────────────────────────────
# 既存ジョブがあればアンロード（エラーは無視）
launchctl unload "$PLIST_PATH" 2>/dev/null || true

if launchctl load "$PLIST_PATH" 2>/dev/null; then
    echo "  ✅ launchd 登録完了（毎朝 8:00 に自動リマインドが起動します）"
else
    echo "  ⚠️  launchd 登録に失敗しました。手動で以下を実行してください:"
    echo "     launchctl load $PLIST_PATH"
fi

# ── エイリアス設定 ───────────────────────────────
ALIAS_LINE="alias task='python3 \"${SCRIPT_DIR}/task.py\"'"
ZSHRC="$HOME/.zshrc"
BASHRC="$HOME/.bash_profile"

echo ""
echo "  ── エイリアス設定 ──────────────────────────"
echo ""

add_alias_to_file() {
    local RC_FILE="$1"
    if [ -f "$RC_FILE" ]; then
        if grep -q "alias task=" "$RC_FILE" 2>/dev/null; then
            echo "  ⚠️  $RC_FILE にすでに task エイリアスがあります（スキップ）"
        else
            echo "" >> "$RC_FILE"
            echo "# タスク管理ツール" >> "$RC_FILE"
            echo "$ALIAS_LINE" >> "$RC_FILE"
            echo "  ✅ $RC_FILE にエイリアスを追加しました"
        fi
    fi
}

if [ -f "$ZSHRC" ]; then
    add_alias_to_file "$ZSHRC"
elif [ -f "$BASHRC" ]; then
    add_alias_to_file "$BASHRC"
else
    echo "  ℹ️  ~/.zshrc が見つかりません。手動でエイリアスを追加してください:"
    echo "     $ALIAS_LINE"
fi

# ── 完了メッセージ ───────────────────────────────
echo ""
echo "  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  🎉 セットアップ完了！"
echo ""
echo "  新しいターミナルを開いてから以下が使えます:"
echo ""
echo "    task add \"企画書を書く\" -p 高 -d 2026-03-26 -t 60分"
echo "    task list"
echo "    task done 1"
echo "    task carryover"
echo "    task remind"
echo ""
echo "  または今すぐ使う場合:"
echo "    python3 \"${SCRIPT_DIR}/task.py\" list"
echo ""
echo "  毎朝 8:00 のリマインドは自動で動作します。"
echo "  通知を今すぐテストする場合:"
echo "    python3 \"${SCRIPT_DIR}/task.py\" remind"
echo ""
