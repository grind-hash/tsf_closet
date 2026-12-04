"""LM Studio(設定画面「補助の文章生成」の送り先)の定数。"""

from __future__ import annotations

# 準備で既定として使うモデル(LM Studio のカタログ上の識別子)
LMSTUDIO_RECOMMENDED_MODEL = "google/gemma-4-e4b"

# 「この PC」のときのつなぎ先。LM Studio のサーバーは既定で 127.0.0.1:1234 で待ち受ける
LMSTUDIO_DEFAULT_PORT = 1234
LMSTUDIO_LOCAL_BASE_URL = f"http://127.0.0.1:{LMSTUDIO_DEFAULT_PORT}"

# 準備で読み込むコンテキスト長。読み込めなかったときは FALLBACK で試す
LMSTUDIO_CONTEXT_LENGTH = 16384
LMSTUDIO_FALLBACK_CONTEXT_LENGTH = 8192

# LM Studio の入手先(設定画面の手順に出す)
LMSTUDIO_DOWNLOAD_PAGE_URL = "https://lmstudio.ai/download"

# LM Studio を動かす場所。local は TSF Closet と同じ PC、remote は LAN 内の別の PC
LMSTUDIO_MODE_LOCAL = "local"
LMSTUDIO_MODE_REMOTE = "remote"
LMSTUDIO_MODES: tuple[str, ...] = (LMSTUDIO_MODE_LOCAL, LMSTUDIO_MODE_REMOTE)

# URL・モデル名・トークンの長さの上限(users の列の長さ)
LMSTUDIO_VALUE_MAX_LENGTH = 255
