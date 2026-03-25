"""
Vercel サーバーレス エントリーポイント
Vercel は api/index.py の `app` 変数を自動認識してサーバーレス関数として実行します
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
sys.path.insert(0, str(Path(__file__).parent.parent))

from app import app  # noqa: F401  ← Vercel がこの `app` を使う
