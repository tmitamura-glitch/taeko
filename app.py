#!/usr/bin/env python3
"""
タスク管理ツール - Web UI
  ローカル: python3 app.py          → JSON ファイル保存、認証なし
  Vercel:  vercel deploy            → Vercel KV 保存、パスワード認証あり
"""

import json
import os
import sys
import threading
import webbrowser
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    redirect,
    render_template_string,
    request,
    session,
    url_for,
)

sys.path.insert(0, str(Path(__file__).parent))
from task import (
    PRIORITY_ICONS,
    PRIORITY_NAMES,
    get_tasks_by_date,
    today_str,
)

app = Flask(__name__)
PORT = 5001

# ── シークレットキー（Vercel では環境変数 SECRET_KEY を必ず設定）──
app.secret_key = os.environ.get("SECRET_KEY", "local-dev-only-key-change-me")

# ── パスワード認証（環境変数 APP_PASSWORD が設定されている場合のみ有効）──
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")

# ─────────────────────────────────────────────────────────────
# ストレージ：ローカル = JSON ファイル / Vercel = KV (Upstash Redis)
# ─────────────────────────────────────────────────────────────
_KV_URL   = os.environ.get("KV_REST_API_URL")
_KV_TOKEN = os.environ.get("KV_REST_API_TOKEN")
_KV_KEY   = "tasks_data"

DATA_FILE = Path(__file__).resolve().parent / "tasks.json"


def load_data() -> dict:
    if _KV_URL and _KV_TOKEN:
        return _kv_load()
    # ローカル JSON
    if not DATA_FILE.exists():
        return {"tasks": [], "next_id": 1}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data: dict):
    if _KV_URL and _KV_TOKEN:
        _kv_save(data)
        return
    # ローカル JSON
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _kv_load() -> dict:
    try:
        import urllib.request as ur
        req = ur.Request(
            f"{_KV_URL}/get/{_KV_KEY}",
            headers={"Authorization": f"Bearer {_KV_TOKEN}"},
        )
        with ur.urlopen(req, timeout=5) as res:
            result = json.loads(res.read()).get("result")
            if result:
                return json.loads(result)
    except Exception:
        pass
    return {"tasks": [], "next_id": 1}


def _kv_save(data: dict):
    try:
        import urllib.request as ur
        value = json.dumps(data, ensure_ascii=False)
        # Upstash REST: POST /{url}/set/{key}  body = JSON value
        body = json.dumps(value).encode()
        req = ur.Request(
            f"{_KV_URL}/set/{_KV_KEY}",
            data=body,
            headers={
                "Authorization": f"Bearer {_KV_TOKEN}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        ur.urlopen(req, timeout=5)
    except Exception as e:
        app.logger.error(f"KV save error: {e}")


# ─────────────────────────────────────────────────────────────
# 認証ヘルパー
# ─────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if APP_PASSWORD and not session.get("logged_in"):
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return decorated


# ─────────────────────────────────────────────────────────────
# HTML テンプレート
# ─────────────────────────────────────────────────────────────
LOGIN_HTML = """
<!DOCTYPE html><html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>ログイン - タスク管理</title>
  <style>
    *{box-sizing:border-box;margin:0;padding:0}
    body{font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans",sans-serif;
         background:#f0f2f8;display:flex;align-items:center;justify-content:center;
         min-height:100vh}
    .card{background:white;border-radius:20px;padding:36px 32px;width:100%;max-width:360px;
          box-shadow:0 4px 24px rgba(0,0,0,.1);text-align:center}
    h1{font-size:1.3rem;margin-bottom:8px}
    p{color:#999;font-size:.85rem;margin-bottom:24px}
    input{width:100%;padding:12px 14px;border:1.5px solid #e8e8ef;border-radius:11px;
          font-size:.95rem;outline:none;margin-bottom:12px;font-family:inherit}
    input:focus{border-color:#7e57c2}
    button{width:100%;padding:13px;background:linear-gradient(135deg,#5c6bc0,#7e57c2);
           color:white;border:none;border-radius:13px;font-size:.95rem;font-weight:700;
           font-family:inherit;cursor:pointer}
    .err{background:#fce4ec;color:#c62828;border-radius:10px;padding:10px;
         font-size:.85rem;margin-bottom:14px}
  </style>
</head>
<body>
  <div class="card">
    <div style="font-size:2rem;margin-bottom:12px">📋</div>
    <h1>タスク管理ツール</h1>
    <p>パスワードを入力してください</p>
    {% if error %}<div class="err">{{ error }}</div>{% endif %}
    <form method="post">
      <input type="password" name="password" placeholder="パスワード" autofocus required>
      <button type="submit">ログイン</button>
    </form>
  </div>
</body></html>
"""

HTML = """
<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>今日のタスク</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Hiragino Sans",
                   "Hiragino Kaku Gothic ProN", "Yu Gothic", sans-serif;
      background: #f0f2f8; color: #1a1a2e; min-height: 100vh;
    }
    .header {
      background: linear-gradient(135deg, #5c6bc0 0%, #7e57c2 100%);
      color: white; padding: 28px 20px 24px; text-align: center;
      position: relative;
    }
    .header-label { font-size: .85rem; opacity: .8; margin-bottom: 6px; }
    .header-date  { font-size: 1.5rem; font-weight: 700; margin-bottom: 18px; }
    .stats { display: flex; justify-content: center; gap: 14px; }
    .stat {
      background: rgba(255,255,255,.18); border-radius: 14px;
      padding: 10px 20px; min-width: 80px;
    }
    .stat-num   { font-size: 1.8rem; font-weight: 800; line-height: 1; }
    .stat-label { font-size: .72rem; opacity: .85; margin-top: 3px; }
    .logout-btn {
      position: absolute; top: 16px; right: 16px;
      background: rgba(255,255,255,.2); color: white; border: none;
      padding: 6px 14px; border-radius: 8px; font-size: .8rem;
      font-family: inherit; cursor: pointer; text-decoration: none;
    }
    .logout-btn:hover { background: rgba(255,255,255,.3); }

    .container { max-width: 660px; margin: 0 auto; padding: 24px 16px 60px; }
    .section-title {
      font-size: .75rem; font-weight: 700; color: #888;
      letter-spacing: .08em; text-transform: uppercase; margin: 0 0 12px 4px;
    }
    .top3-card {
      background: white; border-radius: 18px; padding: 16px 18px;
      margin-bottom: 10px; display: flex; align-items: center; gap: 14px;
      box-shadow: 0 3px 14px rgba(0,0,0,.07); border-left: 5px solid #ddd;
      transition: box-shadow .15s;
    }
    .top3-card:hover { box-shadow: 0 6px 20px rgba(0,0,0,.11); }
    .top3-card.p1 { border-left-color: #ef5350; }
    .top3-card.p2 { border-left-color: #ffa726; }
    .top3-card.p3 { border-left-color: #66bb6a; }
    .rank-badge {
      background: #f0f0f8; color: #777; font-size: .68rem; font-weight: 800;
      padding: 4px 9px; border-radius: 8px; white-space: nowrap; letter-spacing: .04em;
    }
    .task-body   { flex: 1; min-width: 0; }
    .task-title  { font-size: 1rem; font-weight: 600; line-height: 1.4; word-break: break-all; }
    .task-meta   { font-size: .78rem; color: #aaa; margin-top: 3px; }
    .btn-done {
      background: #f0f0f8; color: #666; border: none; padding: 8px 15px;
      border-radius: 10px; font-size: .85rem; font-family: inherit;
      cursor: pointer; white-space: nowrap; transition: all .15s; flex-shrink: 0;
    }
    .btn-done:hover { background: #66bb6a; color: white; }
    .btn-delete {
      background: none; color: #ccc; border: none; padding: 7px 11px;
      border-radius: 9px; font-size: .85rem; font-family: inherit;
      cursor: pointer; transition: all .15s; flex-shrink: 0;
    }
    .btn-delete:hover { background: #fce4ec; color: #ef5350; }
    .task-item {
      background: white; border-radius: 13px; padding: 13px 15px;
      margin-bottom: 8px; display: flex; align-items: center; gap: 12px;
      box-shadow: 0 1px 6px rgba(0,0,0,.05);
    }
    .dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
    .dot.p1 { background: #ef5350; }
    .dot.p2 { background: #ffa726; }
    .dot.p3 { background: #66bb6a; }
    .btn-group { display: flex; gap: 5px; margin-left: auto; }
    .done-item {
      background: white; border-radius: 11px; padding: 11px 14px;
      margin-bottom: 6px; display: flex; align-items: center; gap: 10px;
      opacity: .55; font-size: .9rem;
    }
    .done-check { color: #66bb6a; font-size: 1rem; }
    .empty { text-align: center; padding: 50px 20px; color: #bbb; }
    .empty-icon  { font-size: 2.4rem; margin-bottom: 12px; }
    .empty-title { font-size: 1.1rem; font-weight: 700; color: #999; margin-bottom: 6px; }
    .add-card {
      background: white; border-radius: 18px; padding: 22px 20px;
      margin-top: 28px; box-shadow: 0 3px 14px rgba(0,0,0,.07);
    }
    .add-card h3 { font-size: 1rem; font-weight: 700; margin-bottom: 16px; }
    .form-row { display: flex; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
    .f-input, .f-select {
      padding: 10px 13px; border: 1.5px solid #e8e8ef; border-radius: 11px;
      font-size: .9rem; font-family: inherit; outline: none; background: white;
      transition: border .15s;
    }
    .f-input  { flex: 1; min-width: 120px; }
    .f-input:focus, .f-select:focus { border-color: #7e57c2; }
    .f-select { cursor: pointer; }
    .btn-submit {
      width: 100%; padding: 13px;
      background: linear-gradient(135deg, #5c6bc0 0%, #7e57c2 100%);
      color: white; border: none; border-radius: 13px;
      font-size: .95rem; font-weight: 700; font-family: inherit;
      cursor: pointer; transition: opacity .15s; margin-top: 4px;
    }
    .btn-submit:hover { opacity: .88; }
    .carryover-wrap { text-align: center; margin-top: 22px; }
    .btn-carryover {
      background: none; color: #aaa; border: 1.5px solid #ddd;
      padding: 10px 22px; border-radius: 11px; font-size: .88rem;
      font-family: inherit; cursor: pointer; transition: all .15s;
    }
    .btn-carryover:hover { border-color: #7e57c2; color: #7e57c2; }
    .divider { margin: 24px 0 16px; }
    .flash {
      background: #e8f5e9; color: #2e7d32; border-radius: 12px;
      padding: 10px 16px; margin-bottom: 16px; font-size: .9rem;
    }
  </style>
</head>
<body>
<div class="header">
  {% if has_auth %}
  <form method="post" action="/logout" style="margin:0">
    <button class="logout-btn" type="submit">ログアウト</button>
  </form>
  {% endif %}
  <div class="header-label">📋 タスク管理</div>
  <div class="header-date">{{ date_label }}</div>
  <div class="stats">
    <div class="stat">
      <div class="stat-num">{{ pending|length }}</div>
      <div class="stat-label">未完了</div>
    </div>
    <div class="stat">
      <div class="stat-num">{{ done|length }}</div>
      <div class="stat-label">完了済み</div>
    </div>
  </div>
</div>

<div class="container">
  {% if flash %}<div class="flash">{{ flash }}</div>{% endif %}

  {% if pending %}
    <div class="section-title">⭐ 今日の最重要タスク</div>
    {% for task in pending[:3] %}
    <div class="top3-card p{{ task.priority }}">
      <span class="rank-badge">TOP {{ loop.index }}</span>
      <div class="task-body">
        <div class="task-title">{{ task.title }}</div>
        {% if task.deadline or task.duration %}
        <div class="task-meta">
          {% if task.deadline %}🗓 {{ task.deadline }}　{% endif %}
          {% if task.duration %}⏱ {{ task.duration }}{% endif %}
        </div>
        {% endif %}
      </div>
      <form method="post" action="/done/{{ task.id }}" style="margin:0">
        <button class="btn-done" type="submit">✓ 完了</button>
      </form>
      <form method="post" action="/delete/{{ task.id }}" style="margin:0"
            onsubmit="return confirm('「{{ task.title }}」を削除しますか？')">
        <button class="btn-delete" type="submit">✕</button>
      </form>
    </div>
    {% endfor %}

    {% if pending|length > 3 %}
    <div class="divider"></div>
    <div class="section-title">その他のタスク</div>
    {% for task in pending[3:] %}
    <div class="task-item">
      <div class="dot p{{ task.priority }}"></div>
      <div class="task-body">
        <div class="task-title" style="font-size:.93rem">{{ task.title }}</div>
        {% if task.deadline or task.duration %}
        <div class="task-meta">
          {% if task.deadline %}🗓 {{ task.deadline }}　{% endif %}
          {% if task.duration %}⏱ {{ task.duration }}{% endif %}
        </div>
        {% endif %}
      </div>
      <div class="btn-group">
        <form method="post" action="/done/{{ task.id }}" style="margin:0">
          <button class="btn-done" type="submit">✓</button>
        </form>
        <form method="post" action="/delete/{{ task.id }}" style="margin:0"
              onsubmit="return confirm('削除しますか？')">
          <button class="btn-delete" type="submit">✕</button>
        </form>
      </div>
    </div>
    {% endfor %}
    {% endif %}

  {% else %}
    <div class="empty">
      <div class="empty-icon">{% if done %}🎉{% else %}📝{% endif %}</div>
      <div class="empty-title">
        {% if done %}今日のタスクをすべて完了しました！{% else %}今日のタスクはありません{% endif %}
      </div>
      <div>下のフォームからタスクを追加してください</div>
    </div>
  {% endif %}

  {% if done %}
  <div class="divider"></div>
  <div class="section-title">✅ 完了済み</div>
  {% for task in done %}
  <div class="done-item">
    <span class="done-check">✓</span>
    <span style="text-decoration:line-through">{{ task.title }}</span>
  </div>
  {% endfor %}
  {% endif %}

  <div class="add-card">
    <h3>＋ タスクを追加</h3>
    <form method="post" action="/add">
      <div class="form-row">
        <input class="f-input" type="text" name="title"
               placeholder="タスク名を入力..." required autofocus>
        <select class="f-select" name="priority">
          <option value="高">🔴 高</option>
          <option value="中" selected>🟡 中</option>
          <option value="低">🟢 低</option>
        </select>
      </div>
      <div class="form-row">
        <input class="f-input" type="date" name="deadline">
        <input class="f-input" type="text" name="duration" placeholder="所要時間（例: 30分）">
      </div>
      <button class="btn-submit" type="submit">追加する</button>
    </form>
  </div>

  {% if pending %}
  <div class="carryover-wrap">
    <form method="post" action="/carryover"
          onsubmit="return confirm('未完了タスク {{ pending|length }}件を明日に繰り越しますか？')">
      <button class="btn-carryover" type="submit">📤 未完了タスクを明日へ繰り越す</button>
    </form>
  </div>
  {% endif %}

</div>
</body>
</html>
"""


# ─────────────────────────────────────────────────────────────
# ルーティング
# ─────────────────────────────────────────────────────────────

def _date_label() -> str:
    d = date.today()
    wday = ["月", "火", "水", "木", "金", "土", "日"][d.weekday()]
    return d.strftime("%Y年%m月%d日") + f"（{wday}）"


def _render(pending, done, flash=""):
    return render_template_string(
        HTML,
        date_label=_date_label(),
        pending=pending,
        done=done,
        flash=flash,
        has_auth=bool(APP_PASSWORD),
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if not APP_PASSWORD:
        return redirect(url_for("index"))
    error = ""
    if request.method == "POST":
        if request.form.get("password") == APP_PASSWORD:
            session["logged_in"] = True
            return redirect(request.args.get("next") or url_for("index"))
        error = "パスワードが違います"
    return render_template_string(LOGIN_HTML, error=error)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    data = load_data()
    today = today_str()
    pending = get_tasks_by_date(data, today, "pending")
    done = get_tasks_by_date(data, today, "done")
    return _render(pending, done, flash=request.args.get("msg", ""))


@app.route("/add", methods=["POST"])
@login_required
def add():
    title = request.form.get("title", "").strip()
    if not title:
        return redirect(url_for("index"))
    data = load_data()
    priority = PRIORITY_NAMES.get(request.form.get("priority", "中"), 2)
    deadline = request.form.get("deadline", "").strip() or None
    duration = request.form.get("duration", "").strip() or None
    task = {
        "id": data["next_id"],
        "title": title,
        "priority": priority,
        "deadline": deadline,
        "duration": duration,
        "status": "pending",
        "date": today_str(),
        "created_at": datetime.now().isoformat(),
    }
    data["tasks"].append(task)
    data["next_id"] += 1
    save_data(data)
    return redirect(url_for("index"))


@app.route("/done/<int:task_id>", methods=["POST"])
@login_required
def done(task_id):
    data = load_data()
    for task in data["tasks"]:
        if task["id"] == task_id:
            task["status"] = "done"
            task["done_at"] = datetime.now().isoformat()
            break
    save_data(data)
    return redirect(url_for("index"))


@app.route("/delete/<int:task_id>", methods=["POST"])
@login_required
def delete(task_id):
    data = load_data()
    data["tasks"] = [t for t in data["tasks"] if t["id"] != task_id]
    save_data(data)
    return redirect(url_for("index"))


@app.route("/carryover", methods=["POST"])
@login_required
def carryover():
    data = load_data()
    today = today_str()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    pending = get_tasks_by_date(data, today, "pending")
    for task in pending:
        new_task = task.copy()
        new_task["id"] = data["next_id"]
        new_task["date"] = tomorrow
        new_task["status"] = "pending"
        new_task["created_at"] = datetime.now().isoformat()
        new_task.pop("done_at", None)
        data["tasks"].append(new_task)
        data["next_id"] += 1
        task["status"] = "carryover"
    save_data(data)
    return redirect(url_for("index", msg=f"📤 {len(pending)}件を明日に繰り越しました"))


# ─────────────────────────────────────────────────────────────
# 起動
# ─────────────────────────────────────────────────────────────

def open_browser():
    import time
    time.sleep(1.2)
    webbrowser.open(f"http://localhost:{PORT}")


if __name__ == "__main__":
    print(f"\n  🌐 タスク管理ツール（Web UI）起動")
    print(f"  http://localhost:{PORT}")
    print(f"  終了: Ctrl+C\n")
    threading.Thread(target=open_browser, daemon=True).start()
    app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False)
