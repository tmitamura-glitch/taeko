# タスク管理ツール

今日のタスクを整理して、毎朝 8:00 に macOS 通知でリマインドするシンプルな CLI ツール。

---

## 必要環境

- macOS（M1/Intel どちらでも可）
- Python 3.8 以上（`python3 --version` で確認）

```bash
# Python3 がない場合
brew install python3
```

---

## セットアップ（初回のみ）

```bash
cd /path/to/タスク管理ツール
bash setup.sh
```

`setup.sh` が行うこと:
1. Python3 の確認
2. ログディレクトリ作成（`logs/`）
3. `task.py` に実行権限を付与
4. launchd plist を生成して登録（毎朝 8:00 自動起動）
5. `~/.zshrc` に `task` エイリアスを追加

セットアップ後、**新しいターミナルを開く**と `task` コマンドが使えます。

---

## 使い方

### タスクを追加する

```bash
task add "企画書を書く"
task add "ミーティング準備" -p 高
task add "請求書確認" -p 高 -d 2026-03-26
task add "資料レビュー" -p 中 -t 30分
```

オプション:
| オプション | 説明 | 例 |
|---|---|---|
| `-p` | 優先度（高／中／低、デフォルト: 中） | `-p 高` |
| `-d` | 締切日（YYYY-MM-DD） | `-d 2026-03-26` |
| `-t` | 所要時間メモ | `-t 30分` |

### 今日のタスクを確認する

```bash
task list          # 未完了タスクのみ
task list -a       # 完了済みも表示
task list --date 2026-03-24  # 特定の日付
```

出力例:
```
  📅  2026年03月25日（水） のタスク
  ────────────────────────────────────────────────

  📋 未完了  (3件)

  ⭐ TOP1   [ 1] 🔴 企画書を書く  締切:2026-03-26  [60分]
  ⭐ TOP2   [ 2] 🔴 ミーティング準備
  ⭐ TOP3   [ 3] 🟡 請求書確認

  未完了 3件 ／ 完了 0件 ／ 合計 3件
```

### タスクを完了にする

```bash
task done 1    # ID=1 のタスクを完了
```

### タスクを削除する

```bash
task delete 2  # ID=2 のタスクを削除
```

### 未完了タスクを明日に繰り越す

```bash
task carryover
```

今日の未完了タスクを翌日にコピーします。元タスクは「繰り越し済み」として保持されます。

### 今日のタスクをリマインド（手動）

```bash
task remind
```

ターミナルに一覧を表示し、macOS 通知センターにも送信します。

---

## 毎朝 8:00 の自動リマインド

`setup.sh` 実行後、launchd により自動的に毎朝 8:00 に `task remind` が起動します。

### 動作確認

```bash
# launchd に登録されているか確認
launchctl list | grep selvision

# テスト実行（今すぐリマインドを確認）
task remind
```

### 手動でlaunchd 操作

```bash
# 停止（自動起動を無効化）
launchctl unload ~/Library/LaunchAgents/com.selvision.taskremind.plist

# 再開
launchctl load ~/Library/LaunchAgents/com.selvision.taskremind.plist

# 今すぐ実行（テスト）
launchctl start com.selvision.taskremind
```

### ログの確認

```bash
cat logs/remind.log        # リマインド実行ログ
cat logs/remind_error.log  # エラーログ
```

---

## データファイル

タスクは `tasks.json` にローカル保存されます。

```
タスク管理ツール/
├── task.py          # メイン CLI
├── setup.sh         # セットアップスクリプト
├── tasks.json       # タスクデータ（自動生成）
├── logs/
│   ├── remind.log
│   └── remind_error.log
└── README.md
```

---

## 拡張アイデア（今後の候補）

| 機能 | 概要 |
|---|---|
| **Notion 連携** | Notion データベースとタスクを同期 |
| **Google Calendar 連携** | 締切日をカレンダーイベントとして登録 |
| **Slack / LINE 通知** | 朝の通知を Slack や LINE で受け取る |
| **AI による自動整理** | Claude API でタスクを優先度付け・分類 |
| **週次レビュー** | 1週間の完了タスクをサマリー表示 |

---

## トラブルシューティング

**通知が来ない**
1. システム設定 > 通知 > ターミナル（または Python）が「通知を許可」になっているか確認
2. `task remind` を手動実行してターミナル出力を確認
3. `logs/remind_error.log` を確認

**`task` コマンドが見つからない**
```bash
source ~/.zshrc   # または新しいターミナルを開く
```

**launchd が起動しない**
```bash
launchctl unload ~/Library/LaunchAgents/com.selvision.taskremind.plist
launchctl load ~/Library/LaunchAgents/com.selvision.taskremind.plist
```
