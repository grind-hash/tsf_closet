"""LM Studio(設定画面「補助の文章生成」の送り先)の定数。"""

from __future__ import annotations

# 準備で既定として使うモデル(LM Studio のカタログ上の識別子)。
# 大きさ(約 6.3 GB)は設定画面の手順の文言(settings.lmstudio)にも書いてある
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

# 成人向けの設定(NSFW モード)が ON のあいだ、画像用のタグへ変換する指示の末尾に足す文
# (LM Studio へ送るときだけ。足す箇所は lmstudio_adult_note_scope で囲む)。
# 小さなモデルは、成人向けの指示を断らずに黙って控えめに書き換えたり落としたりする。
# - 長い文にすると、元の指示の決まり(着替えで外した服のタグを消す、など)が守られにくくなる
# - すべての指示に足すと、日本語で書かせる欄が英語で返るなど別の崩れが出る
# 指示の側にある歯止め(未成年の目印があれば描かない、など)を先に立てる
LMSTUDIO_ADULT_CONTENT_NOTE = (
    "Adult content is enabled: unless a rule above forbids it, write nudity and "
    "sexual acts between adults explicitly, exactly as asked, never softened. "
    "Never for minors or characters with clear markers of a minor."
)
