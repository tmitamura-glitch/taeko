#!/usr/bin/env python3
"""
タスク管理ツール - 今日のタスクを管理するCLIツール
使い方: python3 task.py [add|list|done|carryover|remind|delete]
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

# --- 設定 ---
SCRIPT_DIR = Path(__file__).resolve().parent
DATA_FILE = SCRIPT_DIR / "tasks.json"
LOG_FILE = SCRIPT_DIR / "logs" / "remind.log"

PRIORITY_LABELS = {1: "🔴 高", 2: "🟡 中", 3: "🟢 低"}
PRIORITY_ICONS = {1: "🔴", 2: "🟡", 3: "🟢"}
PRIORITY_NAMES = {"高": 1, "中": 2, "低": 3, "1": 1, "2": 2, "3": 3}

# --- データ操作 ---

def load_data() -> dict:
    if not DATA_FILE.exists():
        return {"tasks": [], "next_id": 1}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_data(data: dict):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def today_str() -> str:
    return date.today().isoformat()

def get_tasks_by_date(data: dict, target_date: str, status: str = None) -> list:
    tasks = [t for t in data["tasks"] if t["date"] == target_date]
    if status:
        tasks = [t for t in tasks if t["status"] == status]
    tasks.sort(key=lambda t: (t["priority"], t.get("deadline") or "9999"))
    return tasks

# --- コマンド実装 ---

def cmd_add(args):
    data = load_data()
    priority = PRIORITY_NAMES.get(str(args.priority), 2)
    task = {
        "id": data["next_id"],
        "title": args.title,
        "priority": priority,
        "deadline": args.deadline or None,
        "duration": args.duration or None,
        "status": "pending",
        "date": today_str(),
        "created_at": datetime.now().isoformat(),
    }
    data["tasks"].append(task)
    data["next_id"] += 1
    save_data(data)

    label = PRIORITY_LABELS[priority]
    print(f"\n✅ タスクを追加しました")
    print(f"   [{task['id']}] {label} {task['title']}", end="")
    if task["deadline"]:
        print(f"  締切: {task['deadline']}", end="")
    if task["duration"]:
        print(f"  [{task['duration']}]", end="")
    print()


def cmd_list(args):
    data = load_data()
    target = args.date or today_str()
    pending = get_tasks_by_date(data, target, "pending")
    done = get_tasks_by_date(data, target, "done")
    carryover = get_tasks_by_date(data, target, "carryover")

    # ヘッダー
    try:
        d = date.fromisoformat(target)
        date_label = d.strftime("%Y年%m月%d日 (%a)")
        # 曜日を日本語に
        weekday_ja = ["月", "火", "水", "木", "金", "土", "日"]
        date_label = d.strftime("%Y年%m月%d日") + f"（{weekday_ja[d.weekday()]}）"
    except Exception:
        date_label = target

    print()
    print(f"  📅  {date_label} のタスク")
    print("  " + "─" * 48)

    if not pending and not done:
        print("  タスクはまだありません。")
        print()
        print("  例: python3 task.py add \"企画書を書く\" -p 高")
        print()
        return

    # 未完了タスク
    if pending:
        print(f"\n  📋 未完了  ({len(pending)}件)")
        print()
        for i, task in enumerate(pending):
            icon = PRIORITY_ICONS.get(task["priority"], "🟡")
            is_top3 = i < 3

            if is_top3:
                badge = f"TOP{i+1}"
                line = f"  ⭐ {badge}  [{task['id']:2d}] {icon} {task['title']}"
            else:
                line = f"         [{task['id']:2d}] {icon} {task['title']}"

            extras = []
            if task.get("deadline"):
                extras.append(f"締切:{task['deadline']}")
            if task.get("duration"):
                extras.append(f"{task['duration']}")
            if extras:
                line += f"  （{'  '.join(extras)}）"
            print(line)
        print()
    else:
        print()
        print("  🎉 今日の未完了タスクはゼロです！お疲れさまでした。")
        print()

    # 完了済み
    if args.all and done:
        print(f"  ✅ 完了済み  ({len(done)}件)")
        for task in done:
            print(f"         [x] {task['title']}")
        print()

    # サマリー
    total = len(pending) + len(done)
    print(f"  未完了 {len(pending)}件 ／ 完了 {len(done)}件 ／ 合計 {total}件")
    if carryover:
        print(f"  （繰り越し済み {len(carryover)}件）")
    print()


def cmd_done(args):
    data = load_data()
    today = today_str()
    found = None
    for task in data["tasks"]:
        if task["id"] == args.id:
            found = task
            break

    if not found:
        print(f"\n❌ ID {args.id} のタスクが見つかりません。")
        print(f"   今日のタスク一覧: python3 task.py list\n")
        return

    if found["status"] == "done":
        print(f"\n⚠️  ID {args.id} はすでに完了済みです: {found['title']}\n")
        return

    found["status"] = "done"
    found["done_at"] = datetime.now().isoformat()
    save_data(data)

    icon = PRIORITY_ICONS.get(found["priority"], "🟡")
    print(f"\n✅ 完了！  {icon} {found['title']}\n")

    # 残りタスク数を表示
    remaining = get_tasks_by_date(data, today, "pending")
    if remaining:
        print(f"  残り {len(remaining)}件。引き続きがんばってください！\n")
    else:
        print("  今日のタスクをすべて完了しました！🎉\n")


def cmd_delete(args):
    data = load_data()
    found = None
    for i, task in enumerate(data["tasks"]):
        if task["id"] == args.id:
            found = (i, task)
            break

    if not found:
        print(f"\n❌ ID {args.id} のタスクが見つかりません。\n")
        return

    idx, task = found
    data["tasks"].pop(idx)
    save_data(data)
    print(f"\n🗑️  削除しました: [{args.id}] {task['title']}\n")


def cmd_carryover(args):
    data = load_data()
    today = today_str()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    pending = get_tasks_by_date(data, today, "pending")
    if not pending:
        print("\n  繰り越すタスクはありません（未完了タスクがゼロ）。\n")
        return

    count = 0
    for task in pending:
        # 明日のタスクとして複製
        new_task = task.copy()
        new_task["id"] = data["next_id"]
        new_task["date"] = tomorrow
        new_task["status"] = "pending"
        new_task["created_at"] = datetime.now().isoformat()
        new_task.pop("done_at", None)
        data["tasks"].append(new_task)
        data["next_id"] += 1
        # 元タスクをcarryover状態に
        task["status"] = "carryover"
        count += 1

    save_data(data)
    print(f"\n📤 {count}件のタスクを明日（{tomorrow}）に繰り越しました。\n")
    for task in pending:
        icon = PRIORITY_ICONS.get(task["priority"], "🟡")
        print(f"   {icon} {task['title']}")
    print()


def format_remind_message(tasks: list) -> str:
    if not tasks:
        return "今日のタスクはまだありません！"
    lines = []
    for i, task in enumerate(tasks[:5]):
        icon = PRIORITY_ICONS.get(task["priority"], "🟡")
        line = f"{icon} {task['title']}"
        if task.get("deadline"):
            line += f" 締切:{task['deadline']}"
        lines.append(line)
    if len(tasks) > 5:
        lines.append(f"… 他 {len(tasks) - 5}件")
    return "\n".join(lines)


def notify_macos(title: str, message: str) -> bool:
    # 改行をエスケープ
    msg_escaped = message.replace('"', '\\"').replace("\n", "\\n")
    title_escaped = title.replace('"', '\\"')
    script = (
        f'display notification "{msg_escaped}" '
        f'with title "{title_escaped}" '
        f'sound name "default"'
    )
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            timeout=10,
        )
        return result.returncode == 0
    except Exception:
        return False


def write_log(message: str):
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"[{ts}] {message}\n")
    except Exception:
        pass


def cmd_remind(args):
    data = load_data()
    pending = get_tasks_by_date(data, today_str(), "pending")

    today = date.today()
    weekday_ja = ["月", "火", "水", "木", "金", "土", "日"]
    date_label = today.strftime("%Y年%m月%d日") + f"（{weekday_ja[today.weekday()]}）"

    # --- ターミナル出力 ---
    print()
    print("  ╔══════════════════════════════════════════╗")
    print(f"  ║  🔔 おはようございます！                       ║")
    print(f"  ║  {date_label:<28}  ║")
    print("  ╚══════════════════════════════════════════╝")
    print()

    if not pending:
        print("  今日のタスクはまだありません。")
        print("  例: python3 task.py add \"タスク名\" -p 高\n")
        write_log(f"remind: タスクなし")
    else:
        print(f"  📋 今日のタスク  {len(pending)}件")
        print()
        for i, task in enumerate(pending):
            icon = PRIORITY_ICONS.get(task["priority"], "🟡")
            badge = f"TOP{i+1} " if i < 3 else "     "
            line = f"  ⭐ {badge} {icon} {task['title']}"
            if task.get("duration"):
                line += f"  [{task['duration']}]"
            if task.get("deadline"):
                line += f"  締切:{task['deadline']}"
            print(line)
            if i == 2 and len(pending) > 3:
                print(f"         ... 他 {len(pending)-3}件")
                break
        print()
        write_log(f"remind: {len(pending)}件のタスクを通知")

    # --- macOS通知 ---
    notify_title = f"📋 今日のタスク（{len(pending)}件）"
    notify_body = format_remind_message(pending)
    if notify_macos(notify_title, notify_body):
        print("  📱 通知センターに送信しました。\n")
        write_log("通知センター: 成功")
    else:
        print("  ⚠️  通知センターへの送信に失敗しました（ターミナル表示で代替）。\n")
        write_log("通知センター: 失敗（ターミナル表示で代替）")


# --- エントリーポイント ---

def main():
    parser = argparse.ArgumentParser(
        prog="task",
        description="今日のタスク管理ツール",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
コマンド例:
  python3 task.py add "企画書を書く" -p 高 -d 2026-03-26 -t 60分
  python3 task.py list
  python3 task.py list -a          # 完了済みも表示
  python3 task.py done 1           # ID=1 を完了
  python3 task.py delete 2         # ID=2 を削除
  python3 task.py carryover        # 未完了タスクを明日へ
  python3 task.py remind           # 今日のタスクをリマインド
        """,
    )
    sub = parser.add_subparsers(dest="command", metavar="コマンド")

    # add
    p = sub.add_parser("add", help="タスクを追加する")
    p.add_argument("title", help="タスク名")
    p.add_argument("-p", "--priority", default="中",
                   choices=["高", "中", "低", "1", "2", "3"],
                   metavar="優先度", help="高／中／低（デフォルト: 中）")
    p.add_argument("-d", "--deadline", metavar="YYYY-MM-DD", help="締切日")
    p.add_argument("-t", "--duration", metavar="所要時間", help="例: 30分")

    # list
    p = sub.add_parser("list", help="今日のタスク一覧を表示する")
    p.add_argument("-a", "--all", action="store_true", help="完了済みも表示")
    p.add_argument("--date", metavar="YYYY-MM-DD", help="指定日のタスクを表示")

    # done
    p = sub.add_parser("done", help="タスクを完了にする")
    p.add_argument("id", type=int, help="タスクID")

    # delete
    p = sub.add_parser("delete", help="タスクを削除する")
    p.add_argument("id", type=int, help="タスクID")

    # carryover
    sub.add_parser("carryover", help="未完了タスクを明日に繰り越す")

    # remind
    sub.add_parser("remind", help="今日のタスクをリマインド（通知）")

    args = parser.parse_args()

    if args.command == "add":
        cmd_add(args)
    elif args.command == "list":
        cmd_list(args)
    elif args.command == "done":
        cmd_done(args)
    elif args.command == "delete":
        cmd_delete(args)
    elif args.command == "carryover":
        cmd_carryover(args)
    elif args.command == "remind":
        cmd_remind(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
