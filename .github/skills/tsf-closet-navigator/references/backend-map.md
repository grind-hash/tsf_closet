# バックエンド アーキテクチャマップ

> 最終検証: 2026-08-28 | 対象: `backend/gateway`、`backend/migrations`

## FastAPI 構成

### AI箱庭（2026-11-08 追加）

- `/api/hakoniwa`: `routes/hakoniwa_router.py`、`schemas/hakoniwa.py`、`services/hakoniwa_service.py`。
- `hakoniwa_logic.py` は状態・掟・住民・変身・年代記の純関数、`hakoniwa_prompts.py` と `hakoniwa_generation.py` は設定中のテキストプロバイダによる生成と定型へのフォールバックを担当する。
- `consts/hakoniwa.py` に場所（living / garden / study、背景・家具スロット・英語の情景文）と家具の一覧がある。場所と家具の状態は `hakoniwa_logic.py`（`current_area`・`furniture_layout`・`pick_event_area`・`place_furniture`）。
- `hakoniwa_digest.py` は1日のまとめ（山場・変化・明日の予感）を種類と数値で組み立てる純関数、`hakoniwa_scene.py` は場面絵の提案（`scene_suggestion`）と NovelAI のキャラクター枠つき要求（`scene_request`）を組み立てる。
- 物語の厚み: `hakoniwa_story.py`（世界の違和感と対面・本人と世界の適応・名残・住民の記憶・物語の弧の純関数）、`hakoniwa_story_text.py`（記憶・名残の文とプロンプトの指示ブロック）、定数と文面は `consts/hakoniwa_story.py`。状態は種類と参照で保存し、文は表示・プロンプトのときに言語ごとに組み立てる。掟の切り替え API は対面の出来事を `new_events` で返す。
- 掟の姿・複合の姿: 自作の掟の `appearance_text`(プレイヤーの文)と `appearance_tags`(派生)、住民の `rule_images` / `combo_images`。表示の優先順位は `hakoniwa_logic.own_look`(変身 → 複合 → 掟 → ドレス → 通常)、生成は `HakoniwaService.generate_rule_look` / `generate_combo_look`(住民ごとに直列)。
- 関わり方: `hakoniwa_play.py`（世界のメモ・掟の相性・明日の介入・タッチの気分・会話の履歴と変身指示の判定の純関数）、定数と文面は `consts/hakoniwa_play.py`。会話からの変身は `HakoniwaService._apply_transform` を変身パネルと共有し、V5 の確認が要るときは `needs_confirmation` を返して実行しない。`HakoniwaError` は `hakoniwa_errors.py`。
- 変身は体に付く: `hakoniwa_logic.body_of` / `current_transformation`（実体は `hakoniwa_story`）。入れ替わり中の変身・元に戻す・履歴から戻すは、本人がいま入っている体のエントリへ書き、適応は本人に付ける。文章・表示・住民の表示の `transformation` もこの体で読む。
- 掟の切り替え直後の反応: `hakoniwa_reactions.rule_reactions`（定型文 `consts/hakoniwa_play.RULE_REACTION_TEMPLATES`）。`PUT /rules` の `area_id` で話し手を選び、応答の `reaction` で返す（年代記には残さない）。
- おまかせの住民: `POST /api/hakoniwa/random-residents`（`HakoniwaService.random_residents`）。LLM 版は `hakoniwa_generation.generate_random_resident_profiles`（出力言語の文と英語タグを1回で作る。日本語に簡体字があれば修復を依頼）、作れなければ `hakoniwa_random.template_residents`（語彙は `consts/hakoniwa_random.py`）。世界の作成は `custom_residents` で受け、作成時は生成を呼ばない。
- 実験テーマ: `hakoniwa_play.validate_theme` / `record_theme_day` / `theme_progress`（数値だけ。文はフロント）。自由文のテーマだけ `hakoniwa_prompts.theme_section` で生成に渡し、出来事は1日1件（`advance_day` の `theme_index`）に絞る。
- 観察記録（実績）: 定義は `services/achievements.py` の `HAKONIWA_ACHIEVEMENTS`（category `hakoniwa`、id は `hakoniwa_` 始まり）。集計は `achievement_service._hakoniwa_stats`（全世界の state JSON。観測の事実は `hakoniwa_play.observe` が `_store_state` のたびに `observations` へ積み、集計時にもいまの状態から拾う）。判定は `hakoniwa_service._unlock_hakoniwa_achievements` を `_world_view` で呼び、`new_achievements` で返す（世界を返すのは必ず commit の後）。
- プリセット住民を作り直すときは `consts/hakoniwa.py` の `HAKONIWA_PRESET_REVISIONS` を上げる。既存の世界も `hakoniwa_logic.upgrade_preset_resident`（`normalize_state` から）で性別・タグを新しい設定にし、古い姿の生成画像を外す。同梱の立ち絵の URL にも `?v=版` が付く（例: ritsu は版2で 九条 律 -> 九条 薫、ren は版2で通常の姿を描き直し）。人物そのものを変えた版は `HAKONIWA_PRESET_CHARACTER_REVISIONS` に入れる（性別と生成画像も置き換える）。描き直しだけなら、外見を書き換えていない住民のタグだけを新しくする。
- `hakoniwa_images.py` は世界ごとの画像保存・登録キャラクター立ち絵の複製・姿と場面絵の生成を担当する。`portrait_generation.py` の透過指定は NovelAI V5 のみで有効になる。
- 永続化は `HakoniwaWorld` / `hakoniwa_worlds.state_json` と migration `038_add_hakoniwa_worlds.py`。状態変更は世界単位のロックで直列化する。
- 検証: `tests/unit/test_hakoniwa_*.py`、`test_novelai_transparent_background.py`。DB テストは `isolated_db` を使用する。

- エントリーポイント: `backend/gateway/app.py`
- APIモデル（Pydantic）: `backend/gateway/schemas/`（ドメイン別。下表）
- 内部状態モデル（dataclass）: `backend/gateway/models.py`（難易度プリセット、臨界点、`SessionStats`、`Character`、`PersistedHistory` / `PersistedSession` など）
- ルーター公開: `backend/gateway/routes/__init__.py`
- DBモデル: `backend/gateway/databases/models.py`
- DB初期化・セッション: `backend/gateway/databases/base.py`、`database.py`、`orm.py`
- Alembic: `backend/migrations/versions/`
- `routes/*_router.py` は `app.py` でマウントする。原則 `/api` を付け、互換 API（`system_router` / `novelai_router` / `openai_images_router`）だけ prefix 無し。`app.py` 自体はライフサイクル・CORS・ルーター登録・静的配信のみ。

## API モデル（`gateway/schemas/`）

ルーターとサービスが共有する Pydantic モデル。使うモジュールから直接 import する（`gateway/models.py` からは import しない。テストもルーター経由ではなく `gateway.schemas.*` から import する）。ルーター内に `BaseModel` を定義しない。参照ゼロのモデル（SSE イベント型、`ChatRequest` / `ChatResponse`、`HealthResponse`、`SelfProfile` 等）は分割時に削除済みで、新しいモデルは該当ドメインへ追加する。

| ファイル          | 内容                                                                                                         |
| ----------------- | ------------------------------------------------------------------------------------------------------------ |
| `session.py`      | `SessionResponse` / `HistoryItem` / `SessionSummary` / `SessionListResponse`、プレイメモ、分岐開始、ゲーム開始、履歴選択・リセット |
| `play.py`         | `PlayRequest`（`preview_prompt` 用）と `PlayStreamRequest` / `CharacterReferenceParam`（SSE 送信用）           |
| `conversation.py` | `ConversationMessageResponse`、指示候補生成の `SuggestInstruction*`                                          |
| `parameters.py`   | `SessionStatsResponse`（camelCase alias + `populate_by_name`）、難易度一覧                                    |
| `characters.py`   | `CharacterInfo` / `CharacterListResponse`、セッション人物・人物プリセットの CRUD、人物タグ生成、`CharacterPositionLiteral` |
| `gallery.py`      | エンディングギャラリー                                                                                       |
| `novelai.py`      | インペイント用マスク管理（`MaskSaveRequest` / `MaskInfo` / `MaskListResponse`）と Anlas 残高（`AnlasBalanceResponse` / `AnlasUsageModel`。通常ゲームと Prompt Expander で共用） |
| `common.py`       | `ErrorResponse`                                                                                              |
| `adventure.py`    | Adventure の Run 作成・設定更新・ターン・画像・トーク・プロンプト確認の各リクエスト、`AdventureImageModel` Literal、`SCENARIO_MAX_TURNS_REQUEST_MAX` |
| `prompt_expander.py` | Prompt Expander の全リクエスト / レスポンスと入力値の Literal（`ImageModelLiteral` 等。定数との整合を import 時に assert）、`MangaOptionsModel.to_options()` |
| `settings.py`     | アプリ設定（`SettingsModel` / `SettingsUpdateRequest`）、互換ユーザー設定（`UserSettings*`）、自分自身モードのプロフィール生成・保存 |
| `gallery.py`      | ギャラリー一覧・詳細・削除（`GalleryItem` / `GallerySession` / `DeleteResponse`）とエンディングギャラリー                      |
| `favorites.py` / `memory.py` / `aivisspeech.py` / `avatar.py` / `achievements.py` | 各ルーターのリクエスト / レスポンス |
| `character_chat.py` | キャラチャットの作成 / 姿の差し替え（`CharacterChatSourceRequest`: セッション or Prompt Expander エントリ必須）と発言（`CharacterChatMessageRequest`、上限 `consts/character_chat.MESSAGE_MAX`。`use_web_search` / `use_weather` は設定画面のトグルで、案内役キャラだけに効く。`request_play_proposal` は「おすすめのプレイを聞く」ボタンからの送信で、案内役キャラでは判定 LLM を省いて必ず提案する） |

## ルーター

| 実パス              | ファイル                        | 主な責務                                                                        |
| ------------------- | ------------------------------- | ------------------------------------------------------------------------------- |
| `/api/game`         | `routes/game_router.py`         | セッション、プレイSSE、会話、履歴、画像、属性、プレイメモ、プロンプト、指示候補。ハンドラーは入力の受け取りと HTTP / SSE への変換だけで、セッション開始は `game_service.start_session` / `start_custom_session`（`GameServiceError.code` を 400 の `detail.error` に写す。`start-custom` に `custom_character_id` と `use_saved_profile: true` を渡すと保存済みの人物設定で始め、見つからなければ進行中のセッションをリセットせずに `custom_character_not_found`）、会話は `conversation_service`、マスクは `mask_service`、プレイSSE 完了時のプレイメモ更新は `play_with_stream` 側 |
| `/api/game`         | `routes/character_router.py`    | セッション人物、主人公確保、人物プリセット、人物タグ生成                        |
| `/api/adventure`    | `routes/adventure_router.py`    | シナリオテンプレート、Run、ターンSSE、画像再生成                                |
| `/api/gallery`      | `routes/gallery_router.py`      | セッション/履歴一覧、検索、詳細、削除、要約、Markdown/HTMLエクスポート          |
| `/api/favorites`    | `routes/favorites_router.py`    | お気に入り一覧、追加、ラベル変更、削除                                          |
| `/api/achievements` | `routes/achievements_router.py` | 実績一覧と詳細                                                                  |
| `/api/settings`     | `routes/settings_router.py`     | 設定、互換ユーザー設定、セルフプロフィール                                      |
| `/api/nanogpt`      | `routes/nanogpt_router.py`      | NanoGPT の利用状況（`/usage`）とモデル一覧（`/models`）                         |
| `/api/memory`       | `routes/memory_router.py`       | ユーザーメモ本文、生成ジョブ、状態、取消、分析エクスポート                      |
| `/api/aivisspeech`  | `routes/aivisspeech_router.py`  | エンジン/モデル管理、話者一覧、音声合成                                         |
| `/api/prompt-expander` | `routes/prompt_expander_router.py` | Prompt Expander（実験的）: 専用設定、セッション/エントリ、アップロード、LLM 拡張、NovelAI 生成、画像/マスク配信、キャラ提案 |
| `/api/character-chat` | `routes/character_chat_router.py` | キャラチャット（TSF シナリオを経由しないキャラクターとの会話）。`GET /threads`、`POST /threads/base`（案内役キャラ「セレナ」のスレッド。冪等）、`POST /threads/adventure/{run_id}`（TSF シナリオ(恋愛シミュレーション)の攻略対象。run ごとに 1 件・冪等。初回に旧 `talk_log` を取り込む）、`POST /threads`（過去セッション / 履歴 / Prompt Expander エントリの人物から作成。201）、`GET/DELETE /threads/{id}`、`POST /threads/{id}/messages/stream`（SSE: `status{phase: plan|search|propose|reply|portrait|memory}` / `chat_chunk` / `chat_done` / `portrait_image` / `portrait_error` / `cost` / `complete` / `error`）、`PUT /threads/{id}/appearance`（姿の差し替え）、`POST /threads/{id}/appearance/reset`（作成時点の姿へ戻す。adventure 種は「シナリオの姿に合わせる」）、`POST /threads/{id}/appearance/adventure`（adventure 種: `mode` default / partner_portrait / scene）、`POST /threads/{id}/portrait/stream`（立ち絵の描き直し。SSE。任意の JSON `{reference: current|scene|partner, use_precise_reference}`）、`GET /images/{thread_id}/{filename}`。エラーは `detail.code`（`thread_not_found` / `source_not_found` / `image_not_found` は 404、他 400） |
| `/api/avatars` | `routes/avatar_router.py` | 3D モデル(VRM)の登録（唯一の `UploadFile` multipart。`POST` 201、400 `invalid_vrm`、413 `file_too_large`。フォーム欄 `name` / `character_name` / `variant_label` は任意で、`character_name` 未指定ならファイル名 `名前_衣装_….vrm` から自動分類、空文字で未分類）、一覧 `{items}`、更新 `PATCH {name?, character_name?, variant_label?}`（1 つ以上必須、空文字で解除。`AvatarUpdateRequest`）、一括分類 `POST /auto-classify` → `{updated, updated_ids, items}`（未設定のキャラクター名・差分ラベルだけをモデル名の規則で埋める。設定済みは変えない）、削除 204、配信 `GET /{id}/file`（`model/gltf-binary`、inline）。Adventure 対面会話モードで攻略対象の代わりに描く |

### `game_router.py` の主要操作

| 操作                                            | パス                                                                                                                  |
| ----------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| キャラクター一覧、セッション取得/開始/復元/削除 | `/characters`、`/session/{id}`、`/start`、`/start-custom`、`/sessions/{id}/restore`、`DELETE /session`                |
| 通常プレイ                                      | `POST /play/stream`                                                                                     |
| 履歴選択・分岐・削除                            | `/history/{id}/select`、`/history/{id}/branch-session`、`DELETE /history/{id}`、`DELETE /session/{id}/latest-history` |
| 会話                                            | `/chat`、`/chat/stream`、`/conversation/{id}`、会話単体/履歴単位削除                                                  |
| プレイメモ                                      | `PATCH /sessions/{id}/play-memory`、`POST /sessions/{id}/play-memory/regenerate`                                      |
| 指示支援                                        | `POST /suggest-instruction`、`POST /preview/prompt`、`POST /generate-base-tags`                                       |
| 画像支援                                        | `/improve-quality/stream`、`POST /standing-portrait`、`/masks`、`/anlas`                                              |
| 現実改変属性                                    | `POST /attributes`、`GET/DELETE /attributes/{id}`                                                                     |

### 複数人物とプリセット

`character_router.py` は `/api/game` 配下に次を追加する。

- `/session/{session_id}/characters`: セッション人物の一覧・追加
- `/session/{session_id}/characters/ensure-protagonist`: 主人公レコードの冪等確保
- `/session/{session_id}/characters/{character_id}`: 更新・削除
- `/session/{session_id}/characters/from-preset/{preset_id}`: プリセット適用（`on_stage` クエリ）
- `/session/{session_id}/characters/from-group/{group_id}`: 組み合わせプリセットで主人公以外を入れ替え
- `/characters/generate-tags`: 自然文の外見からタグを作る（FEELING_PROVIDER＋ユーザーの `novelai_text_model`）
- `/characters/generate-profile`: 名前・外見・メモから人物の性格プロフィールを生成（FEELING_PROVIDER＋ユーザーの `novelai_text_model`）
- `/characters/resolve-source`: セッション・お気に入り・Prompt Expander の選択から名前と外見を取り出す
- `/character-presets`: プリセット CRUD
- `/character-group-presets`: 組み合わせプリセット（主人公以外の一式）の CRUD

人物ごとに `negative_tags`（character prompt の uc）、`profile_json`（性格）、`on_stage`（登場 ON/OFF）、`thumbnail_url`、`appearance_spec_rev` を持つ。登録は主人公を含め 22 人まで、画像・テキストに載るのは登場中の人物で、画像モデルの上限（V4.5=6 / V5=22）で切り詰める。人物の欄はユーザーの設定で、手番で描いた姿は `history.character_states_json` に残す。一覧・PUT の応答は `look_source`（spec / history / fixed）と `current_tags` を返し、PUT は `reset_look` を受け付ける。

### Adventure

- `GET /templates`
- `POST /setup/generate`
- `POST/GET /runs`、`GET/DELETE /runs/{run_id}`
- `POST /runs/{run_id}/turns/stream`
- `POST /runs/{run_id}/image/stream`
- `POST /runs/{run_id}/choices/regenerate`
- `PATCH /runs/{run_id}/settings`
- `PATCH /runs/{run_id}/reality-rules`（現実改変ルールの全件置換。手番を消費しない）
- `POST /setup/generate` / `POST /runs` / `PATCH /runs/{run_id}/settings` の `companion_mode`（romance の対面会話モード。1手番＝1往復・昼夜なし・ターン数で進行）
- `POST /runs/{run_id}/image/stream` の `target` は `scene` / `portrait` / `partner`（攻略対象の立ち絵のみ。対面会話モードの↻）
- `POST /runs` / `PATCH /runs/{run_id}/settings` の `inventory_enabled`（持ち物システム。全プリセット、作品シナリオでは無視）。`POST /runs/{run_id}/turns/stream` / `preview-prompt` の `input_kind: item_action` ＋ `item_action{item_id, action, target}`（`AdventureItemActionRequest`）
- `GET /images/{run_id}/{filename}`

### 互換/補助API（/api 配下ではないルーター）

`app.py` にはエンドポイントを置かず、次のルーターを prefix 無しでマウントする。

| パス                                             | ファイル                          | 目的                         |
| ------------------------------------------------ | --------------------------------- | ---------------------------- |
| `/health`                                        | `routes/system_router.py`         | プロバイダーを含むヘルス情報 |
| `/api/history/images/{history_id}`               | `routes/history_router.py`        | 履歴画像取得（`/api` 配下）  |
| `/api/history/surroundings/{history_id}`         | `routes/history_router.py`        | 情景画像取得（`/api` 配下）  |
| `/novelai/subscription`、`/novelai/suggest-tags` | `routes/novelai_router.py`        | NovelAI補助                  |
| `/v1/images/edits`、`/v1/images/variations`      | `routes/openai_images_router.py`  | OpenAI互換画像API。multipart の解析と ComfyUI 実行は `services/openai_image_form.py` |

## サービス

### ゲームと生成

| ファイル                  | 主な責務                                                                                                                                                                                                                                                                                                                         |
| ------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `game_service.py`         | 通常プレイの 1 手番。`play_with_stream` は引数を `PlayTurnRequest` にまとめ、`_resolve_turn_context`（セッション作成 / ユーザー設定 / 衣装・マスクのデコード / NovelAI モデル解決 / self_mode の性別上書き）で `TurnContext` を作ってから、指示タイプで 3 つの戦略に分岐する: `_stream_image_only_turn`（画像のみ）、`_stream_action_turn`（場面転換画像 + モノローグ、周囲画像は `_stream_surroundings_image`）、`_stream_transformation_turn`（着せ替え / 現実改変。履歴保存後の タグ → 属性 → パラメータ → 変身回数 → エンディング → 実績 → 画像・料金・完了 は `_stream_post_turn_events`）。共通の段取りは `_load_multi_character_sections`（人物パネル）、`_evaluate_turn_congruence`（性別適合）、`_parse_or_fallback_novelai_prompt`、`_build_image_payload`（直接指定の反映・品質タグ・衣装レイヤー分離）、`_stream_parallel_turn`（テキストと画像の並列生成）、`_emit_cost_and_anlas`。SSE の並びは `tests/unit/test_play_with_stream_characterization.py` が固定している                                                                                                                                                                                                                                                                           |
| `providers.py`            | 生成プロバイダー判定の唯一の入口。`Provider`（StrEnum: selfhost / openrouter / novelai / nanogpt）と `resolve_image_provider` / `resolve_text_provider` / `resolve_image_description_provider`（大文字小文字と未知の値を正規化し、上書き値を優先）。`settings.*_provider` を直接比較しない。文章が NanoGPT で絵だけ NovelAI の構成（`FEELING_PROVIDER=nanogpt`・`IMAGE_PROVIDER=novelai`）では、`route_text_provider` が NovelAI 宛ての補助の文章（絵のタグづくり・実績の分類・性別の判定）を NanoGPT へ回し、NovelAI へは絵の生成だけを送る（`novelai_text_in_use` は False、`nanogpt_text_in_use` は True。`aux_text_provider` の設定は効かない） |
| `http_client.py`          | 外部 API 向け `httpx.AsyncClient` の生成（`async_client(timeout=...)`。timeout は必ず明示し、`httpx.AsyncClient(` を直接書かない）と、レート制限（429）時に 1 回だけやり直す `retry_once_on_rate_limit` / `is_rate_limited`。テストは `httpx.AsyncClient` を monkeypatch すれば差し替えられる |
| `cost_tracker.py`         | 1 操作の API 料金（USD）集計。入口で `begin_cost_tracking()`、LLM / 画像の結果を受けたら `record_cost(cost_usd)`。`contextvars` で受け渡すので `asyncio.create_task` の producer 内の加算も呼び出し元に届く。通常ゲームの SSE `cost` は前回通知からの差分を `_pending_cost_event` で送り、Adventure は終端で合計を送る |
| `llm_json.py`             | LLM 出力から JSON を取り出す共通処理。`strip_code_fence`（コードフェンス除去。各サービスで独自実装しない）、`extract_json_object`（前後の説明文を落として `{...}` を抜く）、`validate_model_json`（Pydantic 検証。文字列内の生改行は `strict=False` で救済）、`generate_validated`（生成→検証→失敗時に 1 回だけ修復依頼→再検証。2 回目失敗は `StructuredOutputError`）。Adventure の director / setup / resolution / 画像プロンプトはすべてこれを使う |
| `llm_service.py`          | OpenRouter/NovelAI/互換LLM呼び出し。プロバイダー分岐は `LLMService._client_for`（feeling / text / stream）と `_vision_or_edit_client_for`（画像説明・画像編集プロンプト。NovelAI に経路が無く openrouter 以外は LiteLLM）の 2 か所だけで、各クライアントは `_OpenRouterTextClient` / `_NovelAITextClient` / `_SelfhostTextClient` で同じ形（`LLMResult`）に揃える                                                                                                                                                                                                                                                                                               |
| `image_generation.py`     | OpenRouter/NovelAI画像生成とプロバイダー共通化。マスク付き生成は `mask_bytes` で `action=infill`＋インペイント用モデルへ自動で切り替わり、マスクの量子化グリッドはベース画像の 1/8（`PROMPT_EXPANDER_MASK_GRID_DIVISOR`）から導く（固定値だと landscape/square で縦横比が崩れる）。NovelAIモデル定義（V5/インペイント対応、SDK Literal用ベースモデル）は `consts/novelai_models.py` が唯一の情報源で、ユーザー選択は User の `novelai_image_model` / `novelai_curated_image_model` から `resolve_user_image_model` で解決し `novelai_model_override` として配管する。精密参照（character reference）を送れるかは `supports_character_references(model)`（V5 は False）で判定し、各サービスで `is_v5_image_model` の否定を書かない。モデル名の Literal（`NovelAIImageModel` / `NsfwImageModel` / `SfwImageModel`、テキストは `consts/novelai_text_models.NovelAITextModel`）も同じ場所から import し、schemas でモデル名を列挙しない |
| `nanogpt_client.py`       | NanoGPT の文章（ストリームあり・なし）・画像・利用状況・モデル一覧の呼び出し。送る項目は許可した物だけ（課金の切り替えにつながる項目は送らない）。モデルの一覧・既定・解像度・文字数上限は `consts/nanogpt.py`、選んだモデルの実行時の設定は `nanogpt_config.py`（`users.nanogpt_text_model` / `nanogpt_image_model` を写す）、換算額の台帳と利用状況の整形は `nanogpt_usage.py`、タグプロンプトの変換は `nanogpt_image_prompt.py`。英文の説明で描かせるモデル（`NanoGPTImageModel.prompt_style` を持つモデル。いまは chroma）では、画像を送る直前に `nanogpt_image_prose.describe_prompt` が文章生成を 1 回行ってタグを英文へ直す（直せなければ、書き出しにタグを続けた形で送る）。描き変えのできない画像モデルでは、通常ゲームが NovelAI Opus と同じプロンプトの連鎖で描く（`providers.image_prompt_chain_enabled()`）。テストの代役サーバーは `tests/support/nanogpt.py` |
| `image_paths.py`          | DB に保存された画像パス文字列（`history_images/...`、`images/characters/...`、旧データの絶対パスやファイル名のみ）を実ファイルへ解決する `resolve_stored_image_path(raw, history_images_dir=...)`。通常ゲームの現在画像、Adventure の開始素材、`session_store.resolve_history_image_file` が共用する（候補順: data 相対 → BASE_DIR 相対 → 文字列どおり → 旧フォルダの `adventure_images` を現在の data へ付け替え → 履歴ディレクトリ直下の同名）。Adventure の画像は `stored_image_path` で data 相対（区切りは `/`）にして保存する |
| `anlas_service.py`        | NovelAI `/user/subscription` からAnlas残高とV5利用上限 `usage` を1コールで取得                                                                                                                                                                                                                                                   |
| `comfy.py`                | selfhost ComfyUI クライアント                                                                                                                                                                                                                                                                                                    |
| `litellm_client.py`       | LiteLLM 統合                                                                                                                                                                                                                                                                                                                     |
| `model_execution_gate.py` | モデル実行の直列化/排他制御                                                                                                                                                                                                                                                                                                      |
| `history_context.py`      | 指示タイプ別の履歴遡及と時系列コンテキスト                                                                                                                                                                                                                                                                                       |
| `clothing_layers.py`      | 衣装レイヤー可視性ルール                                                                                                                                                                                                                                                                                                         |
| `gender_congruence.py`    | 性別適合のルール/LLM判定                                                                                                                                                                                                                                                                                                         |

### プロンプト

| ファイル                            | 対象                                        |
| ----------------------------------- | ------------------------------------------- |
| `prompts.py`                        | 着せ替え、心境、NovelAI、共通画像プロンプト。NovelAI 向け品質タグと nsfw の付与は `enhance_prompt_for_novelai(prompt, nsfw_mode=...)` に一本化（game / adventure で私的ラッパーを持たない） |
| `reality_prompts.py`                | 現実改変                                    |
| `self_mode_prompts.py`              | セルフモード                                |
| `image_only_prompts.py`             | `image_only` 専用画像指示                   |
| `instruction_suggestion_prompts.py` | 指示候補                                    |
| `memory_prompts.py`                 | ユーザーメモ生成/統合                       |
| `summary_prompts.py`                | 要約と分岐状況                              |

### セッション、メモリ、人物

| ファイル                    | 主な責務                                           |
| --------------------------- | -------------------------------------------------- |
| `session.py`                | Session/History/Conversation のストアと復元。履歴削除・巻き戻しと `SessionResponse` 組立は下記へ委譲する薄いメソッドだけ残す |
| `history_revert_service.py` | 履歴の巻き戻し: `delete_latest_history` / `delete_history_entry`(共通の `_remove_history_row`: 画像削除 → 会話削除 → change_log 逆適用 `apply_history_revert` → history 削除 → 直前の履歴へ復元 → 変身回数デクリメント)、分岐時点の stats 再構築 `reconstruct_stats_at_history`。ストアのメソッドは互換のため残り、テストは `session_store.<method>` を patch できる |
| `session_response.py`       | `build_session_response(store, session_id)`: 永続化された Session/History/stats/属性/会話 → `SessionResponse`。`current_image_url` / `build_history_item` / `build_stats_response` / `build_play_memory_response` に分割 |
| `session_branch_service.py` | 履歴地点からのセッション分岐                       |
| `play_memory_service.py`    | セッション単位の自動/ユーザープレイメモ            |
| `memory_job_service.py`     | ユーザー単位メモリ生成ジョブと監査スナップショット |
| `character_service.py`      | SessionCharacter、CharacterPreset、組み合わせプリセット。登場順（主人公→slot 順・登場中のみ・画像モデル上限で切り詰め・`C1` などの ref）を決める `build_stage_roster` を、画像/テキストの人物一覧・LLM 出力との対応・人物別ネガティブ付与 `attach_stage_negatives` で共通に使う。現在の姿は `resolve_character_look`（設定 / 履歴 / 固定）、履歴に残す姿は `build_character_states` |
| `character_profile.py`      | 人物の性格プロフィールの正規化・1 行要約 `format_profile_line_ja`・自動生成、姿ソースの解決 `resolve_character_source` |
| `multi_people_prompts.py`   | 複数人モードのルール文。登場人物一覧があれば名前・一人称・性格を一覧に従わせ、無ければ従来どおり他人物の名前を LLM に任せる |
| `characters.py`             | テンプレートキャラクターメタデータ                 |
| `source_snapshot.py`        | 開始素材（セッション / 履歴 / Prompt Expander エントリ）→ `(snapshot, 画像パス, 外見タグ, nsfw_mode)` の `build_source_snapshot`（`SourceSnapshotError.code`: `source_not_found` / `image_not_found`）、服装・情景タグの判定 `CLOTHING_TAG_PATTERN` / `SCENE_OR_ACTION_TAG_PATTERN`、`history_visual_description`、`identity_tags_only`、人物名と一人称の 3 段解決 `resolve_session_identity`（self_profile → テンプレ → カスタム）。Adventure の `_build_snapshot` はここへ委譲し `AdventureError` に写す。キャラチャットのキャラ作成・姿の差し替えも共用 |
| `portrait_generation.py`    | 立ち絵（全身・単独・白/透過背景）の共通定数 `PORTRAIT_EXTRA_NEGATIVE` / `portrait_prompt_suffix(model)` / `REDRAW_REFERENCE_INSTRUCTION` / `character_reference_entry` と、run に依存しない `generate_portrait_bytes(tags, nsfw_mode, provider, image_model, reference_bytes)`（NovelAI は txt2img で精密参照なし、他は参照画像を編集元に。料金は `record_cost`）。adventure_service は別名で従来どおり参照する |
| `session_search.py`         | セッション横断のフリーワード検索（`escape_like` / `make_snippet` / `matching_session_ids_select` / `fetch_match_snippets`）。ギャラリーの検索とキャラチャットの `search_sessions` が共用（かつて `gallery_router` の私的関数） |
| `character_chat_service.py` | キャラチャット。スレッド CRUD（`get_or_create_base_thread` はユーザーごとに 1 件の案内役キャラ、`get_or_create_adventure_thread` は run ごとに 1 件の adventure 種（`_load_adventure_view` で run を読み、`_sync_adventure_thread` が名前・姿（追従モード `default` / `partner_portrait` / `scene` のとき）・persona の控えを毎回写す。姿の既定は表示モードで決める: 合成モードなら相手が写る最新の場面画像、それ以外は最新の攻略対象立ち絵。3D モデル・Live2D 表示中は `_HeaderBuffer` で返答のヘッダ行 `[expression= gesture=]`(先頭と、モデルが段落ごとに繰り返したもの。行単位で判定し、書き出しがヘッダでありうる行だけ改行まで溜める)を剥がしメッセージ meta に記録(保存時と履歴は `companion_avatar.strip_talk_header_lines`。保存済みの返答も表示・一覧・要約・文脈へ渡すときに `_spoken_text` で残ったヘッダ行を除く)。`recent_adventure_messages(run_id, after_turn)` を Adventure の `_recent_chat_for_run` が次の手番の `recent_talk` として読む）、`create_session_thread` は `build_source_snapshot` + `resolve_session_identity` + プレイメモで作成時点の persona をスナップショット）、`stream_message`（`_thread_locks` 下で 判定 LLM `_plan`（`generate_validated(CharacterChatPlan, context={"allowed_kinds": ...})`。失敗は空計画で続行）→ 現実世界の調べ物があれば `status{phase: search}` → `character_chat_lookups.run_lookups` → 案内役キャラでおすすめのプレイを求められたら（送信の `request_play_proposal` なら判定 LLM と `plan` の進捗を省く。判定の `play_proposal` でも可）`status{phase: propose}` → `_propose_play`（カタログ・自プロフィールの要約・傾向と最近のセッションを根拠に `generate_validated(CharacterChatPlayProposal, context={"catalog", "self_mode_available"})`。失敗はカード無しの枠で続行し、読んだ記録は調べ物に合流） → `generate_feeling_stream(history=直近 `HISTORY_MESSAGES` 件)`（案内役キャラだけ system prompt にいまの日時 `_local_now()` と現実世界の結果を載せる） → 保存（提案カードは character メッセージの `meta.play_proposal`） → 着替え要求なら並列に決めた外見タグで `generate_portrait_bytes` → `SUMMARY_EVERY` 件ごとの要約 → `cost` → `complete`）、`set_appearance_from_source`、`reset_appearance`（`appearance_json["initial"]` に控えた作成時点の姿へ戻す。控えの無い旧スレッドは base なら既定値、session なら最古の `source-*` にフォールバック）、`stream_portrait_regeneration`、`image_file`（`Path(filename).name` で無害化。同梱 `serena.png` は `consts/character_chat.base_portrait_dir()`）。画像は `data/character_chat_images/{thread_id}/`（`source-*.png` はコピー元、`portrait-*.png` は生成立ち絵）。配信ペイロードは `portrait_url` / `portrait_missing` / `can_reset_appearance` と、右パネル用の `persona`（session のみ。心理段階ラベル・数値・変身回数・属性・経緯・服装・プレイメモ・作成時点の PlaySummary 称号/要約・最終プレイ日）。3D モデル(VRM): `_resolve_avatar` が 明示選択(`appearance_json["avatar"]`) → 案内役の同梱 `images/character_chat/serena.vrm`(`/character-chat/avatar/base`) → adventure 種の run の対面会話モデル → `character_name` がキャラ名と一致する登録済み `AvatarModel` → なし(2D) の順で決め、payload `avatar{mode,id,url,source,name,variants,missing,live2d_costume,live2d_costumes}` に載せる。案内役の同梱 Live2D は `consts/character_chat.LIVE2D_COSTUMES`(id・実行素材 URL・表示中だけ system prompt へ渡す姿の説明)の衣装カタログから選び、選択は `appearance_json["avatar"]["live2d_costume"]` に持つ(2D や VRM へ切り替えても保つ)。`set_avatar`(`PUT /threads/{id}/avatar`、`mode` / `avatar_id` / `live2d_costume`)。モデル表示中は種類を問わず `[expression= gesture=]` ヘッダを求め、着替えは `_apply_appearance_tags` で外見タグだけ更新し `appearance_updated` を配信(立ち絵は描かない) |
| `character_chat_lookups.py` | キャラチャットの「調べ物」（LLM なし）: 過去プレイ（DB）の `recent_sessions` / `session_detail` / `search_sessions` / `tendencies` / `recent_adventures` と、現実世界（`real_world_lookup` 経由の外部 API。案内役キャラだけ）の `web_search` / `weather`。判定 LLM に渡す `session_candidates`、トグルと設定有無から使える種類を決める `available_real_world_kinds`。`run_lookups(plan, allowed_kinds=)` は許可外の種類を実行せず `LookupRun(text, real_world_text, details)` を返す（現実世界の結果は返答プロンプトで別枠。`web_search` の明細は `sources[{title,url}]` を持つ）。`is_policy_refused`（判定 LLM の `refused` 印、または検索語か相手の今回の発言が明白な性的語。検索語が無難に言い換えられても発言で止める）の Web 検索は送らず、明細に `refused: "search_policy"` と送らなかった検索語を残して `LookupRun.web_search_refused` を立てる。失敗は「(取得できませんでした)」に落とし `LOOKUP_RENDER_CAP` / `LOOKUP_TOTAL_CAP`（現実世界は `REAL_WORLD_*`）で切る |
| `character_chat_prompts.py` | 判定 LLM / おすすめのプレイの提案 / 返答本文 / 着替えの外見タグ更新 / スレッド要約のプロンプト（純関数）。提案は `play_proposal_system_prompt`（JSON だけ。NSFW OFF は露骨な内容を禁止、自プロフィールが無ければ self_mode は常に false。判定・着替えと取り違えないよう "retrieval planner" / "appearance tags" の語を含めない）で作り、返答には会話のルールより前に `play_proposal_block`（カードの中身と紹介の仕方）か `play_proposal_unavailable_block`（用意できなかった手番。カードがあると言わせない）を差し込む。判定 LLM に現実世界の調べ物を見せるのは `planner_system_prompt(real_world_kinds=)` で許可したときだけ（無ければ従来の文面）。案内役キャラの返答には `current_time_block`（いまの日時。オフセットは `%z`）と `real_world_block`（アプリの外の文章として扱わせる枠）を過去プレイの結果の後ろに置く。Web 検索を利用規約で見送った手番は `web_search_refusal_block` で、話し始めの一文で謝って理由を伝えてから自分の知識で答えさせる。ユーザーメモリは `memory_block` の弱い枠で包む（`build_memory_priority_instruction` の「最優先」は使わない）。着替えの外見タグは英語限定: 出力に日本語(CJK)が混じれば `non_english_tag_parts` で検出し、混じった要素を `rejected_previous_output` として 1 回だけ再生成、それでも残れば `appearance_tags_not_english` を投げて立ち絵は描かず `portrait_error` になる(glm-4-6 が依頼文を丸写しした事例への対処) |
| `character_chat_models.py`  | `CharacterChatPlan`（`play_proposal` を含む） / `CharacterChatLookup` / `CharacterChatAppearanceOutput`（寛容 validator。上限は `consts/character_chat.py`。使ってよい調べ物の種類は検証 context の `allowed_kinds` で渡し、無ければ過去プレイの 5 種だけ。`web_search` の検索語は 8 語まで、現実世界の種類は 1 手番に種類ごと 1 件）。`CharacterChatPlayProposal` だけは誤ったカードを出さないよう、検証 context の `catalog` に無いキャラクターと許可外の指示タイプ（`image_only` 等）を検証エラーにして修復リトライに回す |
| `character_chat_play_proposal.py` | おすすめのプレイ（案内役キャラの提案カード）の材料と保存形（LLM なし）。`build_play_catalog`（テンプレートキャラ `template:{id}` と、作成済みキャラを新しい順に `PLAY_PROPOSAL_CUSTOM_MAX` 件まで `custom:1..N`。uuid はプロンプトに出さない。検証 context にもそのまま使う）、`grounding_plan`（`tendencies` / `recent_sessions` のうち判定 LLM が未実行の種類）、`self_profile_hint`、`play_proposal_meta`（`{kind: "play", title, reason, character{source, id, name}, self_mode, first_instruction{instruction_type, text}}`。キャラ情報はカタログから写す）、`PlayProposalOutcome` |
| `real_world_lookup.py`      | 現実世界の情報の取得（キャラチャットの案内役キャラ用）。天気は Open-Meteo（`WEATHER_LOCATION`、キー不要、30 分キャッシュ）、Web 検索は Tavily（`TAVILY_API_KEY`、`search_depth=basic` で 1 回 1 クレジット、関連度 0.4 未満と http(s) 以外の URL を捨て、文面は 1 行に潰して長さを切る）。Tavily の利用規約（ポルノ・性的に露骨な内容の検索を禁止）に合わせ、明白な性的語を含む検索語は `violates_search_policy` で判定し、`tavily_search` 自身も送らずに `SearchPolicyError` を投げる。`real_world_configuration()` は設定有無の真偽値だけを返す（`GET/PUT /api/settings/user` の `web_search_configured` / `weather_configured`） |
| `conversation_service.py`   | 通常ゲームのチャット。`build_chat_context`（セッション・統計・履歴・人物の解決とプロンプト組み立て。ユーザー発言はここで保存）→ `chat`（一括生成 + 言語リトライ + 保存 + プレイメモ更新）/ `chat_stream`（逐次生成。`{type: text|done|error}` の dict を返し、SSE 化はルーター）。セッション無しは `SessionNotFoundError` |
| `custom_sessions.py`        | カスタム画像セッションの補助（`normalize_gender`、`history_images/custom/` の画像・メタデータ・`session_{id}.json` の読み書き、`list_custom_characters`、サムネイルを読まない `list_custom_character_profiles`、ID の形を確かめて読む `load_custom_character_profile`）。ルーターと `game_service` / `instruction_suggestion_service` が共用する |
| `mask_service.py`           | インペイント用マスクの一覧・保存（履歴は最新 20 件を保持）・削除と、システム/履歴/プリセットの実ファイル解決。失敗は `MaskError(code)` |
| `settings_service.py`       | User設定                                           |

### 独立機能

| ファイル                                              | 主な責務                                                                                                                                                                       |
| ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `avatar_service.py`                                   | 3D モデル(VRM)の検証・保存・配信。GLB ヘッダと JSON チャンクだけを読み `extensions.VRM`(0.x) / `VRMC_vrm`(1.0) の meta を `{title, author, license, license_url, allowed_user, commercial}` に正規化（追加依存なし）。アップロードは `settings.avatar_models_dir`（既定 `data/avatar_models`）へ `.part` にストリーム書きし、`settings.avatar_upload_max_bytes`（既定 128 MiB。画像プロキシ用 `multipart_max_part_size` 8 MiB は使わない）を超えたら中断、検証後に `{id}.vrm` へ `os.replace`。`resolve_avatar_file` は bare filename しか通さない。`AvatarError.code` は `invalid_vrm` / `file_too_large` / `avatar_not_found` / `file_missing`。衣装差分の分類: `classify_avatar_filename`（`名前_衣装_髪型Ver` → (キャラクター名, 差分ラベル)。区切り無し・空は未分類）、`update_avatar`（None 据え置き、空文字で解除。`rename_avatar` はその薄い包み）、`list_avatar_variants`（同じ `character_name` を `variant_label` 順で自身込み。未分類は自身のみ、未登録は空）、`auto_classify_avatars`（全モデルのうち未設定の項目だけを `classify_avatar_filename(model.name)` で埋めて更新分を返す。名前が meta.title 由来のモデルは規則に合わず対象外）、`avatar_variant_label` / `avatar_display_name`（`キャラクター / 差分`） |
| `adventure_service.py`                                | Run作成・ディレクター/解決・ターン・画像の編成（旧トークモード `stream_talk` / `talk_log` は撤去。`_build_turn_contexts(recent_talk=)` は `_recent_chat_for_run` がキャラチャットから読んだ発言を受ける。`consume_talk_log` / 公開エイリアス `sanitize_visual_state` / `speech_rule_from_state` / `romance_partner_visual_entry` をキャラチャットが使う）。`create_run` は `CreateRunRequest` を受け、`_resolve_scenario_source`（作品テンプレート / リプレイ元 / 新規） → `_build_scenario_definition`（舞台・目的・制約・手数） → `_setup_romance`（主人公解決と相手・バイト・カタログの LLM 設計） → `_generate_opening`（開幕シーン + 服装/画風の方針） → `_copy_opening_images` → `_build_initial_state` → `_persist_new_run` → `_generate_opening_visuals`。`stream_turn` は冪等性チェック → `_prepare_turn_state`（旧 run の補正・手番0スナップショット） → `_build_turn_contexts` → `_stream_turn_narrative` → `_produce_turn_resolution` と `_produce_turn_visuals`（`_TurnVisualJob`。背景・立ち絵・相手立ち絵・合成シーンをキューへ積む）の並列実行 → `_collect_turn_artifacts`（`_TurnArtifacts` に回収しつつ途中の画像イベントを配信） → `_apply_turn_state`（フォールバック・romance/テンプレート反映・持ち物・タイムリミット・`_merge_output`。`_TurnStateResult`） → `_persist_turn` → `_turn_result_payload` → turn / image / cost / complete。run ロック・client_turn_id の冪等性・SSE の並びは分解前と同じ。画像生成は `_generate_image_unlocked`（合成シーン） / `_generate_portrait_unlocked` / `_generate_partner_portrait_unlocked` / `_generate_background_image_unlocked` が `_resolve_provider_and_model`・`_character_reference_entry`・`_dispatch_image_generation`（料金集計と空応答チェック）を共用する。LLM 出力の Pydantic モデルは `adventure_models.py` |
| `adventure_models.py`                                 | Adventure の LLM 出力モデル（`AdventureDirectorOutput` / `AdventureResolutionOutput` / `AdventureRomanceResolutionOutput` / `AdventureVisualOutput` / `AdventureSetupOutput` / `AdventureImagePromptOutput`）と選択肢の正規化（`_sanitize_choices` / `_default_director_choices`）。崩れた LLM 出力を検証エラーへ落とさず切り詰め・既定値で受ける規則はここに集約 |
| `adventure_romance.py`                                | romance プリセットの決定論ロジック（日数/好感度/金銭/ギフト採点/告白）。境界値は `consts/adventure_romance.py`。対面会話モードの台本ルール `romance_script_format_guidance`・現在地キー `romance_location_key`・昼夜タグ除去 `strip_romance_time_of_day`、トークモードの キャラチャット(adventure 種)へ渡す関係性の要約 `talk_relationship_context` と直近の場面 `recent_scene_context` もここ（旧トークモードの `talk_log` 操作は撤去済み） |
| `adventure_inventory.py`                              | 持ち物システム（全プリセット、既定 OFF）。判定 LLM の World Event（`WorldEvent` / `coerce_world_events`）と現実改変ターンの `RealityPatch`（`coerce_reality_patch`）の寛容 validator、`apply_world_events`（所持・数量・能力を検証して適用）/ `apply_reality_patch`（検証なしで書き換え）/ `resolve_item_action`（パネル操作の検証。純関数）/ `apply_item_resolution`（着脱・破棄の確定適用）、NPC 名の照合 `resolve_npc_name`、LLM・配信ビュー（`lean_inventory_for_llm` / `npc_states_for_llm` / `worn_inventory_items` / `public_inventory_view` / `public_npc_states`）、プロンプト文（`INVENTORY_NARRATIVE_INSTRUCTION` / `WORLD_EVENTS_INSTRUCTION` / `REALITY_PATCH_INSTRUCTION` / `INVENTORY_VISUAL_INSTRUCTION`）。語彙・上限は `consts/adventure_inventory.py` |
| `adventure_template_loader.py`                        | `scenarios/*.json` の検証とローカライズ                                                                                                                                        |
| `favorite_service.py`                                 | FavoriteOutfit CRUD                                                                                                                                                            |
| `export_service.py`                                   | MarkdownとNovel HTML ZIP生成                                                                                                                                                   |
| `summary_service.py`                                  | プレイ要約                                                                                                                                                                     |
| `aivisspeech_service.py`                              | AivisSpeechの導入、起動、合成、WAV結合                                                                                                                                         |
| `achievements.py`                                     | 実績の定義（`ACHIEVEMENTS` カタログ）・検索・判定（`check_achievement(s)` / `get_global_stats` → `AchievementStats`）。ルーターと `game_service` の両方がここを import する（ルーターに判定ロジックを置かない） |
| `achievement_service.py`、`achievement_classifier.py` | 実績の永続化（累積カウント・解除記録）と分類                                                                                                                                                                 |
| `tag_classifier.py`                                   | 変身タグ分類                                                                                                                                                                   |
| `prompt_expander_service.py`、`prompt_expander_prompts.py` | Prompt Expander。`PromptExpanderSettings`（`users.prompt_expander_settings_json`）、セッション/エントリ CRUD、画像ファイル（`data/prompt_expander_images/{session}/{entry}.png`）、`expand_prompts`（NovelAI テキストモデル固定）、`generate_entry`（`image_service.generate_image(provider_override="novelai", raw_prompt=True)`）、キャラ提案（メモリに加え `input_text`=欄の下書きを受け、両方空のときだけ `memory_empty`）。プロンプト原文・サニタイズは `prompt_expander_prompts.py`（タグ/漫画モードには日本語の空似言葉ルール `JAPANESE_TAG_GLOSSARY_RULE`（ショーツ→panties）を付け、指示に「ショーツ」がある場合は `replace_false_friend_tokens` で単独タグ shorts を panties に置換）。画像配信は `FileResponse(filename="{entry_id}.png", content_disposition_type="inline")`。漫画モードの記法（「」『』【】《》・コマ番号）は `extract_manga_notation` / `build_manga_notation_block` / `ensure_manga_notation_texts`、自動ナレーションは `MangaOptions.narration`（設定 `manga_narration`）。ネーム下書きは `draft_manga_script`（`build_manga_script_prompts` / `sanitize_manga_script`、`POST /manga-script`）。境界値は `consts/prompt_expander.py`（V5=22 人 / V4.5=6 人、画像モデル 4 種、サイズ 3 種、漫画モードのコマ数 0〜6 / レイアウト / セリフ言語）、テキストモデルは `consts/novelai_text_models.py` が唯一の情報源。精密参照は `generate_entry` が `references[]`（history/entry/upload は `resolve_source` を i2i 元と同じ経路で再利用、character はプリセットの立ち絵）を `_resolve_reference_image` で bytes にし、`character_references=[{image, type, include_outfit, strength, fidelity}]` を全件渡す（最大 6 枚 `PROMPT_EXPANDER_REFERENCE_MAX_COUNT`。検証は `_validate_precise_references` で 1 枚ごと）。キャスト（名前付きのキャラ参照）は `ExpandParams.cast` / `MangaScriptParams.cast` で受け、`build_cast_block` と `CAST_CHARACTER_RULE`（キャラ枠を `{name, prompt}` で出させる）を足し、`_fill_cast_appearance` が `identity_signature.fill_missing_identity_tags` で抜けたカテゴリだけ補う。`identity_signature` は `source_snapshot` 経由でこの module を import するため、`identity_signature` と `character_preset_portrait` は関数内で遅延 import する。背景透過は `transparent_background`（漫画モード時は無効）で送信用プロンプトにだけ `apply_transparent_background`（V5 `transparent background, no shadow` / V4.5 `simple background, white background, no shadow`、negative に `multiple views, reference sheet, character sheet, turnaround` を `merge_tags` で冪等併合）を掛け、エントリの `final_prompt` は接尾辞なしで保存する。`expand_prompts` は `transparent_background` で `build_positive_system_prompt` に背景を書かせない規則（`TRANSPARENT_BACKGROUND_RULE_TAGS` / `_JA`、漫画モードでは無視）を足す。参照種別 3 種・既定 character/0.85/1.0・Anlas 5/枚・透過タグは `consts/prompt_expander.py`。背景透過タグの強調は `transparent_emphasis`(0〜3、既定2)→`emphasize_tag` で V4.5 の `simple background`/`white background` にだけ `{}` を掛ける（V5 は常に無強調）。`merge_tags` の重複判定は `clothing_layers.normalize_tag_for_match` で強調記法を外してから行う。インペイントは `inpaint_mask`（新規描画の base64）または `inpaint_mask_entry_id`（保存済みマスクの再利用）を `mask_bytes` として `generate_image` に渡し、i2i 元が無ければ `inpaint_requires_source`(422)。マスクは `{entry_id}_mask.png` として画像と同じ場所に保存し（`entry_mask_file` / `resolve_entry_mask_file`）、`GET /entries/{id}/mask` で配信、`delete_entry` は画像とマスクの両方のパスを返す |

## 永続化モデル

| モデル                                                  | 主なデータ                                                             |
| ------------------------------------------------------- | ---------------------------------------------------------------------- |
| `User`                                                  | UI/生成/TTS/メモリ設定。NovelAI画像モデル選択（NSFW用/非NSFW用）、Prompt Expander 専用設定 JSON（`prompt_expander_settings_json`）を含む |
| `Session`                                               | 現在画像、active、変身回数、セッションプレイメモ                       |
| `History`                                               | 指示、指示タイプ、画像、情景画像、心境、前後記述、seed                 |
| `SessionStats`                                          | bloom、shame、adaptation、臨界点、難易度                               |
| `Conversation`                                          | セッション会話                                                         |
| `TransformationTag`                                     | 衣装、露出、年齢印象                                                   |
| `SessionAttribute`                                      | 現実改変属性                                                           |
| `AdventureRun`                                          | シナリオ状態、現在/初期/背景/立ち絵画像、設定、開始素材（session/history または `source_prompt_expander_entry_id`） |
| `AdventureTurn`                                         | 入力、語り、状態差分、画像、立ち絵、画像状態                           |
| `SessionCharacter`                                      | セッション人物の外見、位置、ロック、主人公フラグ                       |
| `CharacterPreset`                                       | 再利用可能な人物定義                                                   |
| `FavoriteOutfit`                                        | UserとHistoryを結ぶお気に入り                                          |
| `CharacterChatThread`、`CharacterChatMessage`           | キャラチャット。スレッドは `kind`（base / session / adventure）、`source_run_id`（adventure 種。FK なし。migration `022_add_character_chat_source_run`）、名前・一人称、`persona_json`（作成時点のスナップショット）、`appearance_json`（`identity_tags` / `clothing_tags` / `description` / `portrait_kind` scene\|standing / `source`）、`portrait_path`（data 相対。base で NULL なら同梱 PNG）、開始素材（session / history は FK SET NULL、PE エントリは FK なし）、ローリング要約 `summary_text` / `summary_message_count`。メッセージは `role` user\|character、`content`、`meta_json`（実行した lookups・着替え要求・差し替えた立ち絵名）。migration `021_add_character_chat` |
| `AvatarModel`                                           | 登録済み 3D モデル(VRM)。`name`(80)・`character_name`(80, nullable。同じキャラクターの衣装差分をまとめるグループ名。index `idx_avatar_models_character`)・`variant_label`(80, nullable。差分の説明)・`file_path`(bare filename `{id}.vrm`)・`file_size`・`vrm_spec_version`("0"/"1")・`meta_json`・`created_at`。migration `019_add_avatar_models` / `020_add_avatar_character_variant`。`user_id` は持たない |
| `PromptExpanderSession`、`PromptExpanderEntry`          | Prompt Expander の履歴（1セッション複数エントリ）。エントリは指示（漫画ではネーム）・ネームの下書き元のあらすじ（`synopsis`、migration `041_add_prompt_expander_entry_synopsis`）・拡張モード・最終プロンプト/ネガ/キャラプロンプト・モデル・seed・i2i 強度/ノイズ・サイズ・漫画モード（`manga_mode` / `manga_panel_count`）・参照元（history/entry/upload）・背景透過の印（`transparent_background`）・精密参照（`references_json`: 複数枚の参照元・種別・強度・名前。migration `040_add_prompt_expander_references_json`。それ以前の 1 枚だけのエントリは `reference_kind` / `reference_history_id` / `reference_entry_id`（FK SET NULL） / `reference_type` / `reference_strength` / `reference_fidelity`。migration `015_add_prompt_expander_reference`）・インペイント（`inpaint` / `inpaint_mask_path`。migration `018_add_prompt_expander_inpaint`）・画像パス |
| `PlaySummary`                                           | セッション要約とタイムライン                                           |
| `UserAchievement`、`AchievementCount`、`AchievedEnding` | 実績/エンディング進捗                                                  |
| `ParameterChangeLog`                                    | パラメータ変更監査                                                     |

DB変更では `backend` で Alembic を実行する。DB を使うテストは `tests/conftest.py` の `isolated_db` フィクスチャ（一時 SQLite、外部キー有効、import 済みの全モジュールの `async_session_factory` / `sync_session_factory` を差し替え）を使い、実 DB `backend/data/database.sqlite` には接続しない。ルーター用の固定値スタブ（`StubSessionStore` / `StubSettingsService`）は `tests/support/stubs.py` にある。永続化の真偽はレスポンスだけでなくDB行でも検証する。
