🌐 **日本語** | **[English](README_en.md)**

[![License](https://img.shields.io/badge/license-MIT-green.svg)](License.txt)

<p align="center">
  <img src="repo_resources/brand_image.jpg" alt="TSF Closet" width="720" />
</p>

# TSF Closet

> **TSF Closet** は [nata-water/wakuwaku-transform-magic](https://github.com/nata-water/wakuwaku-transform-magic) を fork し、TSF (性転換) テーマに特化させたインタラクティブ着せ替えゲームです。

キャラクター画像に対して自然言語で衣装変更を指示すると、AI が画像を変換し、キャラクターの心理変化をリアルタイムに描写します。パラメータの変動、臨界点イベントなど、ビジュアルノベル風のゲームシステムを搭載しています。

---

この README は `develop` ブランチの実装を対象としています。配布版は [Releases](https://github.com/grind-hash/tsf_closet/releases) の各バージョンを確認してください。

## スクリーンショット

### ゲームプレイ

|                       初期画面                        |                          着せ替え後                           |
| :---------------------------------------------------: | :-----------------------------------------------------------: |
| ![ゲーム画面 (初期状態)](repo_resources/screen01.png) | ![着せ替え後 (プリンセスドレス)](repo_resources/screen02.png) |

### プレイ要約 & 称号

|                  称号生成前                  |                  称号生成後                  |                      共有用プレビュー                      |
| :------------------------------------------: | :------------------------------------------: | :--------------------------------------------------------: |
| ![称号生成前](repo_resources/screen05_0.png) | ![称号生成後](repo_resources/screen05_1.png) | ![共有用プレビューで保存](repo_resources/screen05_1_2.png) |

### インペイント (部分変更)

|                     マスク編集                     |                        生成中                        |                        結果                        |
| :------------------------------------------------: | :--------------------------------------------------: | :------------------------------------------------: |
| ![インペイント編集](repo_resources/screen05_2.png) | ![インペイント生成中](repo_resources/screen05_3.png) | ![インペイント結果](repo_resources/screen05_4.png) |

### ギャラリー

|                       セッション一覧                        |                       画像一覧                        |
| :---------------------------------------------------------: | :---------------------------------------------------: |
| ![ギャラリー (セッション一覧)](repo_resources/screen04.png) | ![ギャラリー (画像一覧)](repo_resources/screen05.png) |

### 初回セットアップ (NovelAI)

|                     APIキー同意                     |                 サブスクリプション警告                 |
| :-------------------------------------------------: | :----------------------------------------------------: |
| ![APIキー同意モーダル](repo_resources/screen06.png) | ![サブスクリプション警告](repo_resources/screen07.png) |

---

## 主な機能

| 機能                      | 説明                                                                                                                            |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **キャラクター選択**      | 同梱キャラクター、またはキャラクター画面で作ったキャラクター (アップロードした画像を立ち絵にできる)                             |
| **着せ替え実行**          | 自然言語で衣装変更を指示 (例:「バニーレオタードに着替えて」)                                                                    |
| **AI 画像生成**           | ComfyUI / OpenRouter / NovelAI / NanoGPT の 4 プロバイダーを切り替え可能                                                        |
| **心境セリフ生成**        | Vision LLM + Text LLM でキャラクターの反応をストリーミング表示                                                                  |
| **パラメータシステム**    | 開花度・羞恥心・順応度が衣装に応じて変動                                                                                        |
| **臨界点イベント**        | 開花度が閾値に達すると特別な演出セリフが発火                                                                                    |
| **実績システム**          | 12 種類の実績を自動判定                                                                                                         |
| **ギャラリー**            | 過去の変身画像・達成エンディングを閲覧                                                                                          |
| **プレイ要約 & 称号**     | LLM がプレイ履歴から要約と称号 (二つ名) を自動生成                                                                              |
| **共有プレビュー**        | 要約カードを OGP 風画像 (1200×630) で保存・クリップボードコピー                                                                 |
| **インペイント / マスク** | 部分的な衣装変更に対応 (システム / 履歴 / プリセットマスク)                                                                     |
| **キャラクター会話**      | 通常プレイ中の会話に加え、独立した「キャラチャット」でセレナ・過去セッションの人物・シナリオの攻略対象と会話                    |
| **Live2D / VRM 表示**     | キャラチャットで 2D 立ち絵・VRM・セレナ専用 Live2D を選択。Live2D はドレス / プリンセス / バニーに対応（Core の別途配置が必要） |
| **自分自身モード**        | 自分のプロフィールを設定し、パラメータ追跡なしで着せ替え・行動・現実改変をプレイ                                                |
| **TSFシナリオ**           | 変身後の状態から始まるノベルゲーム。恋愛シミュレーション等 5 種のミッション                                                     |
| **対面会話モード**        | 攻略対象と 1 ターン = 1 往復で会話。3Dモデル (VRM) の表示と音声入力に対応 (実験的機能)                                          |
| **Prompt Expander**       | 自然文の指示を NovelAI 用プロンプトへ拡張し、ゲームと独立に画像を生成 (実験的機能)                                              |
| **音声合成**              | AivisSpeech によるセリフの読み上げ (実験的機能)                                                                                 |
| **NAI Diffusion V5 対応** | NSFW / 非 NSFW ごとのモデル選択と残り利用量の表示                                                                               |
| **メモリ**                | 好みメモリ (プレイ横断) とプレイメモ (プレイ内) を生成へ反映                                                                    |
| **お気に入り衣装**        | 履歴画像の☆登録・ラベル付け・一覧からの再開                                                                                     |
| **分岐 / 比較**           | 履歴画像から別セッションを開始、Before/After スライダーで変身を比較                                                             |
| **エクスポート**          | チャット履歴を Markdown / 小説形式 HTML の ZIP で保存                                                                           |
| **複数キャラクター**      | セッションを跨ぐ容姿の永続化とキャラクタープリセット (実験的機能)                                                               |
| **多言語対応**            | 日本語 / English 切り替え (会話言語バリデーション付き)                                                                          |

---

## アーキテクチャ

```mermaid
flowchart TD
    Browser["Browser: React / Live2D / VRM"] -->|HTTP / SSE| Backend["FastAPI :8000"]
    Backend --> Data["SQLite / images / avatars"]
    Backend --> Images["Images: ComfyUI / OpenRouter / NovelAI / NanoGPT"]
    Backend --> Text["Text: LiteLLM + Ollama / OpenRouter / NovelAI / NanoGPT"]
    Backend --> Speech["Speech: AivisSpeech / VOICEVOX-compatible engine"]
    Backend --> Optional["Optional: Jev / Tavily / weather"]
```

### 技術スタック

| レイヤー       | 技術                                                         |
| -------------- | ------------------------------------------------------------ |
| フロントエンド | React 19 + TypeScript + Vite                                 |
| バックエンド   | FastAPI + Python 3.12                                        |
| データベース   | SQLite (aiosqlite + SQLAlchemy + Alembic)                    |
| 画像生成       | ComfyUI (Qwen Image Edit) / OpenRouter / NovelAI / NanoGPT   |
| テキスト生成   | LiteLLM Proxy → Ollama / OpenRouter / NovelAI Text / NanoGPT |
| 国際化         | i18next (ja / en)                                            |
| コンテナ       | Docker Compose (7 サービス)                                  |

---

## クイックスタート

### 配布版で遊ぶ

[Releases](https://github.com/grind-hash/tsf_closet/releases) から OS に合うパッケージ (Windows は `tsf_closet_vX.Y.Z.zip`、Linux は `tsf_closet_vX.Y.Z_linux.tar.gz`) を選び、展開します。`config.env` の `NOVELAI_API_KEY` を設定し (NanoGPT を使うときも同じパッケージで `config.env` を書き換えます)、Windows は `start.bat`、Linux は `bash start.sh` で起動します。ブラウザで `http://127.0.0.1:8000/` を開いてください。詳細はパッケージ同梱の README を参照してください。セルフホストや OpenRouter で遊ぶときは、名前に `_selfhost`・`_openrouter` が付いたパッケージを選びます。

NovelAI と NanoGPT の使い方は 3 通りあります。おすすめは 2 です。

|            | 1. NovelAI だけ | 2. NovelAI ＋ NanoGPT (推奨) | 3. NanoGPT だけ (実験的) |
| ---------- | --------------- | ---------------------------- | ------------------------ |
| パッケージ | `tsf_closet_vX.Y.Z.zip` | 同じ (NanoGPT の API キーを足します) | 同じ (`config.env` を書き換えます) |
| 契約 | NovelAI (Opus 推奨: 月額 $25) | NovelAI (Opus 推奨: 月額 $25) と NanoGPT (月額 $12) | NanoGPT (月額 $12) |
| 文章 | NovelAI | NanoGPT | NanoGPT |
| 絵 | NovelAI | NovelAI | NanoGPT |
| メリット | 追加の契約が要りません<br>絵の機能をすべて使えます | 絵の機能をすべて使えます<br>文章が 1 回の操作で続けて作られます (v0.11 までと同じ流れです)<br>文章の品質が上がります | NovelAI の契約が要りません<br>文章も絵も 1 回の操作で続けて作られます<br>サブスクリプションの枠で、1 日に 100 枚まで絵を描けます |
| デメリット | 文章の生成は 1 回の操作につき 1 回です (心境などはボタンを押して作ります)<br>絵は 1 クリックで 1 枚です<br>好みメモリの生成は使えません | NanoGPT のサブスクリプション (月額 $12) が追加でかかります<br>絵は 1 クリックで 1 枚です | インペイント、精密参照、風景の絵、Prompt Expander は使えません<br>リリースごとの実環境での動作確認は原則として行いません |

料金と枠は 2026 年 12 月時点のものです。2 には、本文は NovelAI のまま、本文以外の文章生成だけを NanoGPT で行う使い方もあります。2 の設定方法はすぐ下に、3 の設定方法と制限は [画像生成プロバイダー](#画像生成プロバイダー) の「NanoGPT 利用時の注意」にあります。

#### 推奨の設定 (`FEELING_PROVIDER=nanogpt`): 文章は NanoGPT、絵は NovelAI

開発者がプレイした印象では、文章を NanoGPT、絵を NovelAI で生成するこの構成 (上の表の 2) が、いちばん品質が良いです。NovelAI の契約に加えて、NanoGPT のサブスクリプション (2026 年 12 月 18 日時点で月額 $12) に登録し、`config.env` を書き換えます。

1. NanoGPT のサブスクリプションに登録し、<https://nano-gpt.com/api> で API キーを作成します。キーの種類は「Subscription only」をおすすめします (枠を使い切っても残高から支払われません)。
2. `config.env` の `FEELING_PROVIDER=novelai` を `FEELING_PROVIDER=nanogpt` に書き換えます。`IMAGE_PROVIDER` と `IMAGE_DESCRIPTION_PROVIDER` は `novelai` のままにします。
3. 同じファイルの `# NANOGPT_API_KEY=your_api_key_here` の行の先頭の `# ` を消し、`your_api_key_here` を NanoGPT の API キーに書き換えて保存します。
4. TSF Closet を起動し直します。文章モデルは設定画面の「NanoGPT」で選びます。

書き換えたあとの `config.env` は、次のようになります (関係する行だけ)。

```env
IMAGE_PROVIDER=novelai
IMAGE_DESCRIPTION_PROVIDER=novelai
FEELING_PROVIDER=nanogpt
NOVELAI_API_KEY=(NovelAI の API キー)
NANOGPT_API_KEY=(NanoGPT の API キー)
```

ソースから起動する場合は、`.env` を同じ内容にします。

> **サポート方針**
>
> v0.13.0以降は、NovelAI版を中心に開発・動作確認を行います（文章にNanoGPTを併用する構成を含みます）。
>
> NanoGPT だけで使う構成は、v0.13.0から実験的に提供します。専用のパッケージは無く、`config.env` を書き換えて使います。絵の機能に制限があり、リリースごとの実環境での動作確認は原則として行いません。
>
> Selfhost版およびOpenRouter版については、引き続き提供しますが、リリースごとの実環境での動作確認は原則として行いません。
>
> 不具合については、開発状況や対応可能な範囲に応じて対応します。

### ソースから起動する場合の前提条件

- Git、Python 3.12+、Node.js 24（開発・CI の基準）
- [uv](https://docs.astral.sh/uv/)（Python パッケージマネージャー）
- 画像・テキスト生成プロバイダーの準備：NovelAI API キー、NanoGPT API キー、OpenRouter API キー、または ComfyUI + LiteLLM / Ollama のセルフホスト環境
- 以下は Windows PowerShell の例です。NovelAI / NanoGPT / OpenRouter 利用時は、画像生成用のローカル GPU は不要です。

### 1. リポジトリと環境変数の準備

```powershell
git clone --branch develop https://github.com/grind-hash/tsf_closet.git
cd tsf_closet

# NovelAI を使う場合。コピー後、.env の NOVELAI_API_KEY を設定
Copy-Item .env.example.novelai .env
```

NanoGPT は `.env.example.nanogpt`、OpenRouter は `.env.example.openrouter`、セルフホストは `.env.example.selfhost` をコピーしてください。既存の `.env` がある場合は上書きせず、必要な設定を追記・変更します。汎用の `.env.example` はセルフホストが既定です。`.env` はリポジトリルートに置きます。

### 2. 依存パッケージとデータベースの準備

```powershell
# リポジトリルートから実行
cd backend
uv sync --frozen
New-Item -ItemType Directory -Force data | Out-Null
uv run alembic upgrade head
cd ../frontend
npm ci
cd ..
```

Linux では `Copy-Item` の代わりに `cp`、データディレクトリ作成には `mkdir -p data` を使います。

### 3. アプリケーション起動

それぞれ別のターミナルをリポジトリルートで開きます。

```powershell
# ターミナル1: バックエンド（ポート8000）
cd backend
uv run uvicorn gateway.app:app --host 0.0.0.0 --port 8000 --reload
```

```powershell
# ターミナル2: フロントエンド（ポート3000）
cd frontend
npm run dev
```

ブラウザで `http://localhost:3000/` を開きます。API 仕様は `http://localhost:8000/docs`、稼働確認は `http://localhost:8000/health` で確認できます。

---

## Docker デプロイ

同梱の `compose.yaml` は GPU を使うセルフホスト構成です。リポジトリルートの `.env`（Compose / LiteLLM 用）と `.env.docker`（バックエンド用）を確認してから起動します。バックエンド設定は `.env.docker` が読み込まれるため、クラウド API キーなどを使う場合もこちらに設定します。起動後は `http://localhost/` を開きます。

```powershell
docker compose up -d
# バックエンドのデータベースマイグレーション適用
docker compose exec backend uv run alembic upgrade head
```

> **注意**: ComfyUI のモデルダウンロード完了まで 1 時間以上かかる場合があります。`docker compose logs -f comfyui` で進行状況を確認してください。

| サービス     | 説明                     | ポート |
| ------------ | ------------------------ | ------ |
| `frontend`   | React + nginx            | 80     |
| `backend`    | FastAPI                  | 8000   |
| `litellm`    | LiteLLM Proxy            | 4000   |
| `litellm_db` | PostgreSQL 16            | 5432   |
| `ollama`     | ローカル LLM (GPU)       | —      |
| `comfyui`    | 画像生成 (GPU)           | 8188   |
| `aivis`      | AivisSpeech Engine (GPU) | 10101  |

**システム要件** (Docker):

- NVIDIA GPU (ollama, comfyui, aivis)
- ストレージ: 100 GB 以上の空き容量
- メモリ: 64 GB 以上推奨

---

## ポータブル版ビルド

Windows / Linux 向けのポータブル配布パッケージを作成できます。以下はリポジトリルートから実行します。

### Windows

```powershell
.\scripts\build_portable.ps1 -Version "dev" -Provider novelai
```

| パラメータ      | 説明                                              | デフォルト |
| --------------- | ------------------------------------------------- | ---------- |
| `-Version`      | バージョン文字列                                  | `dev`      |
| `-Provider`     | `novelai` / `selfhost` / `openrouter`             | `novelai`  |
| `-Force`        | 既存出力を上書き                                  | —          |
| `-NoZip`        | ZIP 作成をスキップ                                | —          |
| `-SkipFrontend` | フロントエンドビルドをスキップ                    | —          |
| `-SkipPython`   | Python 環境構築をスキップ                         | —          |

出力先: `dist/tsf_closet_v{Version}/` (`novelai` 以外は `dist/tsf_closet_v{Version}_{Provider}/`)

### Linux

```bash
bash scripts/build_portable_linux.sh --version dev --provider novelai
```

`--provider` は `novelai` / `selfhost` / `openrouter` を指定できます。`--force`、`--no-archive`、`--skip-frontend`、`--skip-python` にも対応します。ビルドには Node.js / npm、curl、tar、bc などが必要です。

出力先: `dist/tsf_closet_v{Version}_linux/`（`novelai` 以外は `dist/tsf_closet_v{Version}_{Provider}_linux/`。アーカイブは `.tar.gz`）。

NanoGPT だけで使う構成の専用パッケージは作りません。`novelai` で作ったパッケージの `config.env` を書き換えて使います (手順は `config.env` のコメントと同梱の README にあります)。

両 OS とも Python とビルド済みフロントエンドを同梱します。生成 API、セルフホスト用サーバー、音声合成エンジンは別途必要です。

依存は `backend/uv.lock` と `frontend/package-lock.json` に記録した版のとおりに入れます（両 OS とも uv が必要です）。`pyproject.toml` や `package.json` を変えたときは、先に `uv lock`（`backend` で実行）や `npm install` で lock を更新してください。フロントエンドの `node_modules` は `npm ci` で入れ直すため、開発サーバーは止めてから実行してください。

---

## 画像生成プロバイダー

環境変数 `IMAGE_PROVIDER` で切り替え:

| プロバイダー | 環境変数例                               | 必要なもの                            |
| ------------ | ---------------------------------------- | ------------------------------------- |
| `selfhost`   | `COMFYUI_BASE_URL=http://127.0.0.1:8188` | NVIDIA GPU + ComfyUI                  |
| `openrouter` | `OPENROUTER_API_KEY=sk-...`              | OpenRouter API キー                   |
| `novelai`    | `NOVELAI_API_KEY=pst-...`                | NovelAI API キー (Opus 推奨)          |
| `nanogpt`    | `NANOGPT_API_KEY=...`                    | NanoGPT API キー (サブスクリプション) |

テキスト生成 (心境セリフ) も同様に `FEELING_PROVIDER` で切り替え可能です。NovelAI で絵を描くときは、文章を NanoGPT で生成する `FEELING_PROVIDER=nanogpt` を推奨します (手順は [配布版で遊ぶ](#配布版で遊ぶ) の「推奨の設定」を参照してください)。

> **OpenRouter 利用時の注意**
>
> - R18 / NSFW モードの画像生成・画像編集には**対応していません** (対応モデルが現時点で見つかっていないため)。
> - 内部で nano banana を利用しているため、「バニーガール」など一部のプロンプトがコンテンツフィルターに抵触し、画像生成エラーになる場合があります。

> **NAI Diffusion V5**
>
> - NSFW / 非 NSFW それぞれで使用する画像生成モデル (V4.5 Full / V5 Full / V4.5 Curated / V5 Curated) を設定画面から選択できます。
> - V5 の残り利用量を表示します (上限到達後の生成は Anlas を消費します)。
> - 精密参照は V4.5 と V5 (Full / Curated) で利用できます (V5 Full の節約モードは対象外)。V5 では「衣装」の参照と「衣装も参照する」を選べ、強度は 5.0 まで上げられます (忠実度は V5 で廃止)。V5 のインペイントとは併用できません。

> **NanoGPT 利用時の注意**
>
> - サブスクリプション (入力トークンは週ごと、画像は 1 日ごとの枠) での利用を想定しています。API キーの種類は「Subscription only」をおすすめします (枠を使い切っても残高から支払われません)。サブスクリプションは個人での利用が前提で、1 つの API キーを何人かで使う使い方には向きません。
> - 文章モデル (GLM 5.4 / 5.3 / 4.7 / 4.6、DeepSeek V4 Pro / V4 Flash、MiMo V2.6 Pro、Gemma 4 31B) と画像モデル (Chroma / Z-Image Turbo / Qwen Image / HiDream) は設定画面の「NanoGPT」で選びます。GLM 5.4 と DeepSeek V4 Pro は入力トークンを 2 倍で数えます。
> - 今週の入力トークン、今日の画像の残り、料金 (従量課金に換算した参考額と実際の請求額) を各画面に表示します。1 回の操作で 2 枚以上の画像を生成するときは、先に枚数を確認します。
>
> **NovelAI と併用するとき**
>
> - 絵は NovelAI で描くので、インペイント、精密参照、風景の絵、Prompt Expander は NovelAI だけのときと同じように使えます。
> - `NANOGPT_API_KEY` を設定すると、設定画面の「補助の文章生成」の送り先に NanoGPT を選べます。本文以外の文章生成を NanoGPT で行い、本文と絵は NovelAI のままです。
> - **推奨の設定:** `NANOGPT_API_KEY` を設定し、`FEELING_PROVIDER` だけを `nanogpt` にすると (`IMAGE_PROVIDER` と `IMAGE_DESCRIPTION_PROVIDER` は `novelai` のまま)、文章はすべて NanoGPT、絵は NovelAI で生成します。絵のタグづくりも NanoGPT で行うので、NovelAI へ送るのは絵の生成と Prompt Expander だけになります。絵は 1 クリックで 1 枚です。
>
> **NanoGPT だけで使うとき (実験的)**
>
> - `IMAGE_PROVIDER` / `IMAGE_DESCRIPTION_PROVIDER` / `FEELING_PROVIDER` をすべて `nanogpt` にすると、文章も画像も NanoGPT で生成します。配布版では `tsf_closet_vX.Y.Z.zip` の `config.env` をこのように書き換え、`NANOGPT_API_KEY` を設定します (`NOVELAI_API_KEY` は雛形の値のままで構いません)。
> - いまの絵を元に描き変えられる画像モデルは Qwen Image だけです。ほかの画像モデルでは、通常プレイのときに絵を読めるモデル (GLM 5.4) がいまの絵を見て次の絵のプロンプトを作ります。
> - インペイント、精密参照、風景の絵、Prompt Expander は使えません。

---

## ゲームシステム

### パラメータ

| パラメータ          | 範囲       | 説明                                           |
| ------------------- | ---------- | ---------------------------------------------- |
| 開花度 (bloom)      | 0 〜 100   | 女性化への順応度。衣装の露出度・カテゴリで増加 |
| 羞恥心 (shame)      | 0 〜 100   | 露出度の高い衣装で上昇。開花速度に影響         |
| 順応度 (adaptation) | -50 〜 +50 | 正は積極的、負は抵抗的な心理状態               |

### 難易度

| 難易度              | 羞恥心初期値 | 開花倍率 | 順応倍率 |
| ------------------- | ------------ | -------- | -------- |
| easy (抵抗しやすい) | 70           | 0.5x     | 1.0x     |
| normal (普通)       | 50           | 1.0x     | 1.0x     |
| hard (堕ちやすい)   | 30           | 1.5x     | 1.2x     |

### 臨界点イベント

開花度が閾値に達すると、キャラクターが特別な演出セリフを発します:

| 閾値 | 内容                             |
| ---- | -------------------------------- |
| 25%  | 女性化への違和感を自覚           |
| 50%  | 抵抗と快楽の狭間で揺れる         |
| 75%  | 女性としての感覚を受け入れ始める |
| 100% | 完全に女性として順応             |

### エンディング (4 種類)

| エンディング       | 条件概要                        |
| ------------------ | ------------------------------- |
| 快楽開花エンド     | 開花度 100 + 露出系変身が最多   |
| 自己受容エンド     | 開花度 100 + 可愛い系変身が最多 |
| 抵抗の限界エンド   | 変身 15 回 + 開花度 50 未満     |
| 好奇心の暴走エンド | 開花度 100 + タグ分散           |

### 実績システム (12 種類)

変身回数、女装回数、コレクション数、開花度などの条件に応じて自動的にアンロックされます。

---

## TSFシナリオ (アドベンチャーモード)

変身後の状態 (セッションの任意の時点) を起点に、独立したノベルゲーム形式のシナリオをプレイできます。メインメニューの「TSFシナリオ」から開けます (設定画面の「TSFシナリオ」で非表示にもできます)。

- **ミッション**: 「恋愛シミュレーション」「潜入」「脱出・帰還」「交渉」「なりすまし・着替え」の 5 種類。舞台・ゴール・制約は AI による自動生成のほか、直接入力や用意された作品シナリオ (「女装してプリンセスにならないと出られない部屋」) からの選択に対応
- **恋愛シミュレーション**: 日数制 (昼・夜) の進行、好感度、所持金、バイト、ギフトショップ、告白、エンディング後のエピローグ。主人公には別セッションや Prompt Expander の画像を使用でき、攻略対象が主人公を呼ぶ「呼び名」も指定可能
- **現実改変**: 「現実改変：〜」で世界ルールを宣言し、以降のすべての判定に適用 (手番を消費しない属性付与も可能)
- **トーク**: 手番を消費しない雑談。好感度・所持金・日数は変わらず、会話の内容は次の手番の物語に引き継がれる
- **BGM 自動選曲**: 場面に合わせて BGM を自動選曲 (楽曲は Suno AI 製)。BGM テスト画面で試聴可能
- **語りと口調**: 語りの人称 (一人称 / 二人称 / 三人称) と、主人公・攻略対象の口調を指定可能
- **その他**: 手番の巻き戻し、場面画像のプロンプト編集・再生成、ログ表示、Anlas 消費の見積もり表示に対応
- NovelAI に加えて NanoGPT / OpenRouter / セルフホスト (ComfyUI) でもプレイ可能 (プロバイダーにより一部機能が制限されます)

処理フローの詳細は [docs/adventure-flow.md](docs/adventure-flow.md) を参照してください。

<!-- TODO: screenshot repo_resources/screen08_adventure_title.png (ミッション選択) / repo_resources/screen09_adventure_sim.png (恋愛シミュレーションの HUD) -->

### 対面会話モード

恋愛シミュレーションで有効化できるモードです (既定 OFF)。攻略対象が目の前に立ち、1 ターン = 1 往復の会話になります。昼・夜の区切りは無く、設定したターン数の往復で結果が確定します。

- 画像は攻略対象の立ち絵と背景 (場所が変わったときだけ) のみを生成します。セルフホスト (ComfyUI) では背景を txt2img 用ワークフロー (`COMFYUI_TXT2IMG_WORKFLOW_PATH`) で生成します
- セリフ読み上げに対応。本文の「名前「セリフ」」行だけを AivisSpeech で自動再生し、再生中は BGM の音量を下げます
- マイクによる音声入力に対応 (Chrome / Edge)。ブラウザの音声認識を使うため、Chrome では音声が Google のサーバーへ送られます

<!-- TODO: screenshot repo_resources/screen10_adventure_companion.png (対面会話モード + 3Dモデル) -->

---

## キャラチャット / Live2D

設定の「Experimental（実験的機能）」で「キャラチャット」を有効にすると、メニューから `/talk` を開けます。

- **案内役セレナ**: 好みメモリや過去のプレイを踏まえて会話し、おすすめのプレイを提案します。
- **過去セッションの人物**: 履歴の画像・心境・経緯を引き継いで会話を開始できます。TSFシナリオの攻略対象との会話にも対応します。
- **姿と音声**: 2D 立ち絵、登録済み VRM、セレナ専用 Live2D を選択でき、AivisSpeech で返答を読み上げます。Live2D はドレス / プリンセス / バニーの切り替え、全身 / 寄り表示、表情・まばたき・口の動きに対応します。
- **調べ物**: セレナの Web 検索は `TAVILY_API_KEY` と設定画面での有効化が必要です。天気の都市は `WEATHER_LOCATION` で設定します。

Live2D Cubism Core はリポジトリに含まれません。[配置手順](frontend/public/live2d/vendor/README.md) に従い、`live2dcubismcore.min.js` をソース版では `frontend/public/live2d/vendor/`、配布版では `backend/static/live2d/vendor/` に配置してください。配置しなくても 2D 立ち絵で利用できます。Live2D Core・モデルの利用条件はそれぞれの配布元を確認してください。

---

## 3Dモデル (VRM) アバター

対面会話モードで、攻略対象の立ち絵の代わりに 3D モデル (VRM 0.x / 1.0) を表示できます。設定画面の「3Dモデル (VRM)」からドラッグ＆ドロップで登録します。

- 読み上げの音素タイミングに合わせて口が動き、返答ごとに表情と身振りが変わります
- ファイル名が「キャラクター名_衣装_髪型Ver.vrm」の形なら、キャラクターと衣装差分を自動で分類します。同じキャラクターの差分が 2 つ以上あると、着替えの場面に合わせてモデルが切り替わります
- 登録済みモデルのプレビューで、表情と身振りの見え方を確認できます
- FBX や PMX は VRM に変換してから登録してください。モデルの利用条件は各配布元の規約に従ってください

<!-- TODO: screenshot repo_resources/screen13_avatar_preview.png (3Dモデルプレビュー) -->

---

## Prompt Expander

自然文の指示を LLM で NovelAI 用プロンプトに拡張し、ゲームとは独立に画像を生成・保存できる実験的機能です。設定画面の「Experimental」から「Prompt Expander」を有効にすると、メインメニューに表示されます。

- 出力形式は「日本語文」「タグ」から選択。セッション単位で履歴を管理し、「欄へ復元」「このプロンプトで再生成」「i2i元にする」「通常プレイで使う」「TSFシナリオで使う」が行えます
- キャラクタープロンプトに対応 (V5 系は最大 22 件、V4.5 系は最大 6 件)。メモリから好みのキャラクター像を提案してスロットへ挿入できます
- 漫画 (コマ割り) モード (NAI Diffusion V5 系専用): コマ数・コマ割り・読み順 (既定は日本式の右→左)・セリフの言語を指定。あらすじから記法付きネームの下書きにも対応
- インペイント (部分修正)、精密参照 (V5 Full の節約モード以外、参照 1 枚あたり追加の Anlas を消費。V5 はインペイントと併用不可)、画像の背景透過、画面へのドラッグ＆ドロップに対応

<!-- TODO: screenshot repo_resources/screen11_prompt_expander.png (漫画モード) -->

---

## 音声合成 (AivisSpeech)

AivisSpeech エンジンによるセリフの読み上げに対応した実験的機能です。設定画面の「音声合成 (AivisSpeech)」から有効化します。

- 通常プレイのチャット読み上げ、TSFシナリオ (対面会話モード) のセリフ自動再生、キャラチャットの返答読み上げに対応
- VOICEVOX 互換エンジンへの接続にも対応
- 音声の初期音量は 50% で、音量と再生速度を調整できます

<!-- TODO: screenshot repo_resources/screen12_settings_tts.png (音声合成設定) -->

---

## メモリ (好みメモリ / プレイメモ)

- **好みメモリ**: 過去のプレイログを分析し、好みのシチュエーションを自動生成します。生成されたメモリは自由に編集でき、プレイを跨いで着せ替え・現実改変・行動などの指示、指示文の提案、画像生成に反映されます
- **プレイメモ (実験的機能)**: プレイごとの経緯を自動的に要約し、そのプレイ内の生成に反映します。維持したい設定や希望はユーザーメモとして手動設定できます。有効時はチャットごとに自動メモを生成するため、応答完了までの時間が長くなる場合があります

---

## API エンドポイント

主なエンドポイントを抜粋しています。リクエスト・レスポンスの最新スキーマは、起動後の `http://localhost:8000/docs` または `/openapi.json` を参照してください。表中の `/` はプレフィックス自体を示します（末尾スラッシュなし）。

### Game (`/api/game`)

| メソッド | パス            | 説明                                     |
| -------- | --------------- | ---------------------------------------- |
| `POST`   | `/start`        | ゲームセッション開始                     |
| `POST`   | `/start-preset` | キャラクター画面のキャラでセッション開始 |
| `POST`   | `/play/stream`  | 着せ替え実行 (SSE ストリーミング)        |
| `GET`    | `/characters`   | キャラクター一覧取得                     |
| `GET`    | `/session`      | アクティブセッション取得                 |
| `GET`    | `/sessions`     | セッション一覧 (ページネーション)        |
| `DELETE` | `/session`      | セッションリセット                       |
| `GET`    | `/chat/stream`  | キャラクターとの会話 (SSE ストリーミング) |
| `GET`    | `/endings`      | エンディング一覧                         |
| `GET`    | `/masks`        | マスク一覧取得                           |

### Gallery (`/api/gallery`)

| メソッド | パス                             | 説明                                  |
| -------- | -------------------------------- | ------------------------------------- |
| `GET`    | `/`                              | ギャラリーアイテム一覧                |
| `GET`    | `/sessions`                      | セッション別ギャラリー                |
| `GET`    | `/{item_id}`                     | アイテム詳細 (前後ナビ付き)           |
| `DELETE` | `/{item_id}`                     | アイテム削除                          |
| `GET`    | `/sessions/{session_id}/summary` | プレイ要約・称号の取得                |
| `POST`   | `/sessions/{session_id}/summary` | プレイ要約・称号の生成 (`?language=`) |

### Achievements (`/api/achievements`)

| メソッド | パス                | 説明         |
| -------- | ------------------- | ------------ |
| `GET`    | `/`                 | 実績一覧取得 |
| `GET`    | `/{achievement_id}` | 実績詳細取得 |

### Settings (`/api/settings`)

| メソッド | パス    | 説明             |
| -------- | ------- | ---------------- |
| `GET`    | `/user` | ユーザー設定取得 |
| `PUT`    | `/user` | ユーザー設定更新 |

### その他のルーター (概要)

| プレフィックス         | 説明                                                                                 |
| ---------------------- | ------------------------------------------------------------------------------------ |
| `/api/adventure`       | TSFシナリオ (Run / テンプレート / 手番 SSE / トーク SSE / 現実改変 / 巻き戻し / BGM) |
| `/api/prompt-expander` | Prompt Expander (セッション / エントリ / 拡張 / 生成 / 漫画ネーム / 設定)            |
| `/api/character-chat`  | キャラチャットのスレッド作成・削除、会話 SSE、姿・モデル切り替え、立ち絵生成         |
| `/api/avatars`         | 3Dモデル (VRM) の登録・自動分類・配信                                                |
| `/api/aivisspeech`     | 音声合成 (`/synthesize`、viseme タイムライン付き `/synthesize-timed`、エンジン管理)  |
| `/api/memory`          | 好みメモリの生成ジョブ・本文編集                                                     |
| `/api/favorites`       | お気に入り衣装の一覧・登録・ラベル変更                                               |
| `/api/game` (複数人物) | セッション人物の管理とキャラクタープリセット                                         |

### SSE イベント (`/api/game/play/stream`)

| イベント      | データ                                  |
| ------------- | --------------------------------------- |
| `text`        | キャラクターの心境セリフ (チャンク形式) |
| `image`       | 生成画像の Base64 データ                |
| `tags`        | 衣装タグ情報 (カテゴリ・露出度)         |
| `stats`       | パラメータ変動値                        |
| `critical`    | 臨界点到達時の演出セリフ                |
| `ending`      | エンディング判定結果                    |
| `achievement` | 実績アンロック通知                      |
| `complete`    | 処理完了                                |

料金 (`cost`)・Anlas 残量 (`anlas`)・処理エラー (`error`) などのイベントも送信します。

---

## 環境変数一覧

<details>
<summary>クリックで展開</summary>

### 共通

| 変数名                       | 説明                                                                               | デフォルト |
| ---------------------------- | ---------------------------------------------------------------------------------- | ---------- |
| `PORT`                       | サーバーポート                                                                     | `8000`     |
| `LOG_LEVEL`                  | ログレベル                                                                         | `info`     |
| `IMAGE_PROVIDER`             | 画像生成プロバイダー (`selfhost` / `openrouter` / `novelai` / `nanogpt`)           | `selfhost` |
| `IMAGE_DESCRIPTION_PROVIDER` | 画像説明プロバイダー                                                               | `selfhost` |
| `FEELING_PROVIDER`           | 心境生成プロバイダー                                                               | `selfhost` |
| `ENABLE_PROMPT_PREVIEW`      | TSFシナリオのプロンプト確認機能                                                    | `false`    |
| `TAVILY_API_KEY`             | キャラチャットのセレナが使う Web 検索 (Tavily) の API キー。設定画面のトグルと併用 | (なし)     |
| `WEATHER_LOCATION`           | キャラチャットのセレナが天気を調べる都市名 (例: `Tokyo`、Open-Meteo でキー不要)    | (なし)     |
| `LMSTUDIO_API_KEY`           | LM Studio の API トークン (設定画面で未入力のときの予備。準備は設定画面の「補助の文章生成」で行う) | (なし)     |
| `LMSTUDIO_REQUEST_TIMEOUT`   | LM Studio の応答を待つ秒数                                                         | `600`      |
| `JEV_PROVIDER`               | 構造化判定 (判断専用モデル) の経路 (`off` / `openrouter` / `typesafe` / `nanogpt`) | `off`      |
| `JEV_LIVE_TARGETS`           | Jev の判定を実際の挙動へ反映する対象 (空ならログのみ)                              | (なし)     |
| `TYPESAFE_API_KEY`           | TypeSafe AI を直接利用する場合の API キー                                          | (なし)     |

### ComfyUI (selfhost)

| 変数名                            | デフォルト                                                                                                                                                                                      |
| --------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `COMFYUI_BASE_URL`                | `http://127.0.0.1:8188`                                                                                                                                                                         |
| `COMFYUI_WORKFLOW_PATH`           | `workflows/qwen_image_edit_template.json`                                                                                                                                                       |
| `COMFYUI_TXT2IMG_WORKFLOW_PATH`   | 未設定時は `COMFYUI_WORKFLOW_PATH` のファイル名の `image_edit` を `image_txt2img` に置き換えたもの (無ければ `workflows/qwen_image_txt2img_template_local.json`)                                |
| `COMFYUI_GAME_WORKFLOW_PATH`      | 着せ替えゲームのワークフロー。未設定時は `workflows/qwen_image_edit_template_local.json` (VRAM 8GB 程度なら GGUF 版の `workflows/qwen_image_edit_template_local_gguf.json`)                     |
| `COMFYUI_GAME_NSFW_WORKFLOW_PATH` | 着せ替えゲームの NSFW 時のワークフロー。未設定時は `workflows/qwen_image_edit_template_local_nsfw.json` (VRAM 8GB 程度なら GGUF 版の `workflows/qwen_image_edit_template_local_nsfw_gguf.json`) |
| `COMFYUI_REQUEST_TIMEOUT`         | `180`                                                                                                                                                                                           |

### LiteLLM (selfhost)

| 変数名                  | デフォルト (.env.example)                     |
| ----------------------- | --------------------------------------------- |
| `LITELLM_BASE_URL`      | `http://127.0.0.1:4000`                       |
| `LITELLM_LLAVA_MODEL`   | `ollama/ministral-3:14b-instruct-2512-q4_K_M` |
| `LITELLM_LLM_MODEL`     | `ollama/ministral-3:14b-instruct-2512-q4_K_M` |
| `LITELLM_FEELING_MODEL` | `ollama/ministral-3:14b-instruct-2512-q4_K_M` |

セルフホスト構成 (`.env.example.selfhost`) では 3 つのモデルの既定値は `gemma4:e4b` です。

### OpenRouter

| 変数名                    | デフォルト (.env.example)       |
| ------------------------- | ------------------------------- |
| `OPENROUTER_API_KEY`      | (必須)                          |
| `OPENROUTER_IMAGE_MODEL`  | `google/gemini-2.5-flash-image` |
| `OPENROUTER_VISION_MODEL` | `google/gemini-3-flash-preview` |
| `OPENROUTER_LLM_MODEL`    | `google/gemini-3-flash-preview` |

### NanoGPT

NanoGPT で文章を生成するには、`NANOGPT_API_KEY` に加えて `FEELING_PROVIDER=nanogpt` が必要です (推奨の設定。`IMAGE_PROVIDER` と `IMAGE_DESCRIPTION_PROVIDER` は `novelai` のままにして、絵は NovelAI で描きます)。`NANOGPT_API_KEY` を書いただけでは、本文は NovelAI のままです (設定画面の「補助の文章生成」の送り先に NanoGPT を選べるようになります)。絵も NanoGPT で描くとき (実験的) は、`IMAGE_PROVIDER` と `IMAGE_DESCRIPTION_PROVIDER` も `nanogpt` にします。

| 変数名                  | デフォルト        |
| ----------------------- | ----------------- |
| `FEELING_PROVIDER`      | (必須: `nanogpt`) |
| `NANOGPT_API_KEY`       | (必須)            |
| `NANOGPT_TEXT_TIMEOUT`  | `120`             |
| `NANOGPT_IMAGE_TIMEOUT` | `180`             |
| `NANOGPT_VISION_MODEL`  | `z-ai/glm-5.4`    |

文章モデルと画像モデルは環境変数ではなく、設定画面の「NanoGPT」で選びます。`NANOGPT_VISION_MODEL` は、選んだ文章モデルが画像を読めないときに、絵を読む生成で使うモデルです。

### TypeSafe AI (Jev) — 実験的

テキストを生成しない判定専用モデル。性別適合判定・セレナの調べ物の必要性・変身タグ分類を、
汎用 LLM に JSON を書かせる代わりに型付きの質問として問い合わせます。
生成プロバイダーとは独立した軸なので、`IMAGE_PROVIDER` などの構成は変えずに足せます。

既定は `off` で、**API キーが設定されているだけでは使いません**。有効にすると選んだ経路
(`openrouter` なら `OPENROUTER_API_KEY`) に課金されます。設定例は `.env.example.jev` を参照してください。

`nanogpt` を選ぶと、`NANOGPT_API_KEY` で NanoGPT の判断専用モデルを呼びます。サブスクリプションの対象の
モデルは週の入力トークンの枠の中で呼べ (請求はありません)、利用量は NanoGPT の利用状況の欄に出ます。
`JEV_MODEL` が空のときは用途ごとの既定を使います。セレナの調べ物と Web 検索の安全性判定は
`perplexity-ai/pplx-decider-v1.3`、性別適合判定と変身タグ分類は `eu-jev/eu-jeff-1.0.0` です
(後の 2 つは成人向けの指示文や外見の文がそのまま入力に入るため、提供元の規約に合わせて分けています)。
Jev (`typesafe/jev-1.13` など) も指定できます。指定できるモデルと使えないモデルは `.env.example.jev` にまとめています。
NanoGPT を経由しても、各モデルの提供元の利用規約はそのまま適用されます。

モデルは用途ごとに `JEV_MODEL_CHAT` (セレナの調べ物と検索の安全性判定) / `JEV_MODEL_CONGRUENCE` (性別適合判定) /
`JEV_MODEL_TAGS` (変身タグ分類) で変えられます (どの経路でも使えます)。`off` にした用途では判断専用モデルを呼ばず、
入力も送りません。

| 変数名                         | デフォルト            |
| ------------------------------ | --------------------- |
| `JEV_PROVIDER`                 | `off`                 |
| `JEV_MODEL`                    | (経路ごとの既定)      |
| `JEV_MODEL_CHAT`               | (空 = `JEV_MODEL`)    |
| `JEV_MODEL_CONGRUENCE`         | (空 = `JEV_MODEL`)    |
| `JEV_MODEL_TAGS`               | (空 = `JEV_MODEL`)    |
| `JEV_TIMEOUT`                  | `10`                  |
| `JEV_LIVE_TARGETS`             | (空 = すべてシャドー) |
| `JEV_HIGH` / `JEV_LOW`         | `0.7` / `0.3`         |
| `JEV_MIN_CONFIDENCE`           | `0.5`                 |
| `JEV_INPUT_PRICE_USD_PER_MTOK` | `0.042`               |

`JEV_LIVE_TARGETS` が空のあいだは、既存の判定と並べて走らせた結果をログに出すだけで挙動は変わりません
(`jev_shadow` で始まる行)。一致率を確かめてから `congruence` / `chat_lookup` / `search_policy` / `tags`
を 1 つずつ足してください。ログに出すだけのあいだも、入力は判断専用モデルへ送られます。
送りたくない用途は `JEV_MODEL_CHAT` などを `off` にして止めてください。

### NovelAI

| 変数名                          | デフォルト                             |
| ------------------------------- | -------------------------------------- |
| `NOVELAI_API_KEY`               | (必須)                                 |
| `NOVELAI_MODEL`                 | `nai-diffusion-4-5-full`               |
| `NOVELAI_INPAINT_MODEL`         | `nai-diffusion-4-5-full-inpainting`    |
| `NOVELAI_CURATED_MODEL`         | `nai-diffusion-4-5-curated`            |
| `NOVELAI_CURATED_INPAINT_MODEL` | `nai-diffusion-4-5-curated-inpainting` |
| `NOVELAI_STEPS`                 | `28`                                   |
| `NOVELAI_SCALE`                 | `5.0`                                  |
| `NOVELAI_I2I_STRENGTH`          | `0.9`                                  |
| `NOVELAI_TEXT_MODEL`            | `glm-4-6`                              |

### データ永続化

| 変数名               | デフォルト             |
| -------------------- | ---------------------- |
| `DATABASE_PATH`      | `data/database.sqlite` |
| `HISTORY_IMAGES_DIR` | `data/history_images`  |
| `HISTORY_MAX_COUNT`  | `50`                   |
| `CHARACTERS_DIR`     | `images/characters`    |

</details>

---

## キャラクターの追加

[backend/images/characters/characters.json](backend/images/characters/characters.json) を編集し、同ディレクトリに画像を配置します:

```json
[
  {
    "id": "char1",
    "name": "主人公",
    "image_path": "images/characters/char1.png",
    "description": "22歳の会社員。黒髪の短髪で、瞳は黒。白いTシャツと黒の短パン姿。",
    "base_tags": "short black hair, black eyes, white t-shirt, black shorts",
    "pronoun": "僕",
    "personality": "内気で真面目",
    "gender": "man",
    "tsf_attitude": "女の子の格好には抵抗があるが、可愛い服にはこっそり興味がある"
  }
]
```

`id`・`name`・`image_path`・`description` は必須で、ほかは省略できます（`gender` は `man` / `woman`、既定は `man`）。`base_tags` は画像生成に使う外見の英語タグです。性別のタグは `gender` から付くので書かなくてかまいません。

自分の画像で遊ぶときは、キャラクター画面で画像を立ち絵にアップロードし、「このキャラでプレイ」から始めます。

---

## フロントエンド画面

| パス                      | 画面                                 |
| ------------------------- | ------------------------------------ |
| `/` `/play`               | メインゲーム画面                     |
| `/gallery`                | ギャラリー                           |
| `/achievements`           | 実績一覧                             |
| `/endings`                | エンディング一覧                     |
| `/adventure`              | TSFシナリオ (設定で非表示にできる)   |
| `/bgm-test`               | BGM テスト (TSFシナリオ有効時)       |
| `/prompt-expander`        | Prompt Expander (実験的機能で有効化) |
| `/talk` `/talk/:threadId` | キャラチャット（実験的機能で有効化） |
| `/guide`                  | 使い方ガイド                         |
| `/settings`               | 設定                                 |

---

## 開発

作業前に [AGENTS.md](AGENTS.md) と [Constitution](.specify/memory/constitution.md) を確認してください。起動手順はクイックスタートを参照してください。

各コードブロックはリポジトリルートから実行します。検証は変更対象に絞ってください。

```powershell
# フロントエンド
cd frontend
npm run lint
npm run build
npm run test
# E2E を実行する場合はブラウザを事前に導入
npx playwright install chromium
npm run e2e:test
```

```powershell
# バックエンド
cd backend
uv run ruff check .
uv run pytest
```

```powershell
# README の整形確認（Markdown は Prettier）
cd frontend
npx prettier --check ../README.md ../README_en.md
```

### E2E を配布版に向けて流す

E2E の接続先は既定で開発サーバー（`http://localhost:3000`）です。環境変数 `E2E_BASE_URL` を指定すると、配布版（`start.bat` で起動すると `http://127.0.0.1:8000`）に向けて流せます。

```powershell
# 配布版を start.bat で起動してから実行する
cd frontend
$env:E2E_BASE_URL = "http://127.0.0.1:8000"
npm run e2e:test
Remove-Item Env:E2E_BASE_URL
```

API をモックしていないテスト（`regression-core-flow.spec.ts` など）は、配布版の `config.env` の API を実際に呼び、配布版の `backend\data\` にも書き込みます。確認用に別フォルダへ展開した配布版に向け、`npm run e2e:test -- tests/e2e/<ファイル名>` のように流すテストを絞ってください。

### マイグレーション

```powershell
cd backend
uv run alembic revision --autogenerate -m "migration_comment"
uv run alembic upgrade head
```

### データの保存とバックアップ

通常は `backend/data/` に SQLite、生成画像、登録済みモデルなどが保存されます。アプリを停止してからフォルダ全体をバックアップしてください。保存先を環境変数で変更した場合は、その保存先も対象です。Docker では `tsf_closet_backend_data` ボリュームに保存されます。

---

## fork 元との差分

本プロジェクトは nata-waterさんが開発された[wakuwaku-transform-magic](https://github.com/nata-water/wakuwaku-transform-magic) (子供向け変身ごっこアプリ) を fork し、以下の変更を加えています:

- TSF (性転換) テーマへの全面的な書き換え
- パラメータシステムの再設計 (ワクワク度 → 開花度 / 羞恥心 / 順応度)
- エンディング条件の再設計
- NovelAI プロバイダーの追加 (NAI Diffusion V5 対応を含む)
- NanoGPT プロバイダーの追加
- インペイント / マスク機能の追加
- 実績システムの追加
- ギャラリー機能の拡張 (お気に入り衣装、変身の比較、キーワード検索、履歴分岐)
- 会話 (チャット) 機能と独立したキャラチャット / Live2D 表示の追加
- 多言語対応 (i18next)
- Windows / Linux ポータブル版ビルドスクリプト
- 画質改善機能
- TSFシナリオ (アドベンチャーモード) の追加
- 対面会話モードと 3Dモデル (VRM) アバターの追加
- Prompt Expander の追加
- 音声合成 (AivisSpeech) の追加
- 好みメモリ / プレイメモの追加
- 複数キャラクターの永続化とキャラクタープリセットの追加

---

## ライセンス

[MIT License](License.txt) - Copyright (c) 2026 grind-hash（fork 元 wakuwaku-transform-magic の部分は Copyright (c) 2026 nata-water）
