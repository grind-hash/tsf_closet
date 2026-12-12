# フロントエンド アーキテクチャマップ

> 最終検証: 2026-08-28 | 対象: `frontend/src`、`frontend/tests/e2e`

## 起動とルーティング

- `main.tsx`: `BrowserRouter` と全体 Context を提供する。
- `App.tsx`: `App` が `NotificationContainer` を描いてから `AppRoutes` に委譲し、`AppRoutes` が `useLocation()` で画面を切り替える。通常ゲームのSSE送信ボディは `AppMain` で組み立てる。**通知コンテナはルート分岐より外側に置くこと**: `AppMain` の中に置くと、ギャラリー・設定・Adventure・Prompt Expander で出した通知がキューに溜まったまま描画されず、通常プレイ画面へ移動して初めて出るという不具合になる。
- `routes/index.tsx`: パス定数と `getGameSessionPath()` を定義する。RouterProviderはまだ使用しない。

| パス                                          | 画面                 | 備考                                           |
| --------------------------------------------- | -------------------- | ---------------------------------------------- |
| `/`、`/play`、`/play/new`、`/play/:sessionId` | `GamePlayScreen`     | 通常ゲーム、新規開始、復元                     |
| `/gallery`、`/gallery/:sessionId`             | `GalleryScreen`      | セッション/履歴/お気に入り                     |
| `/endings`                                    | `EndingsScreen`      | 常時表示（v0.9.0 で Experimental を廃止）                               |
| `/achievements`                               | `AchievementsScreen` | 実績一覧                                       |
| `/settings`                                   | `SettingsScreen`     | 設定、メモリ、TTS                              |
| `/adventure`、`/adventure/:runId`             | `AdventureScreen`    | 実験設定で有効化、専用Provider                 |
| `/bgm-test`                                   | `BgmTestScreen`      | BGMカタログの試聴。`adventureEnabled`（既定 ON）で有効化 |
| `/prompt-expander`、`/prompt-expander/:sessionId` | `PromptExpanderScreen` | Prompt Expander（実験設定で有効化、専用Provider） |
| `/talk`、`/talk/:threadId`                        | `CharacterChatScreen`  | キャラチャット（実験設定 `experimentalCharacterChatEnabled` か `adventureEnabled` で通る。専用Provider。`/adventure` 配下に置かない） |

## Context

### AI箱庭（2026-11-08 追加）

- `/hakoniwa` と `/hakoniwa/:worldId` は `experimentalHakoniwaEnabled`（既定 OFF）で有効化し、`App.tsx` 内で専用の `HakoniwaProvider` を提供する。
- `contexts/HakoniwaContext.tsx` が世界・住民・掟・再生キュー・生成料金・V5 使用量確認を管理し、`apis/hakoniwa.ts` が API を呼び出す。
- `components/hakoniwa/HakoniwaHub.tsx` が世界一覧と作成、`HakoniwaWorldView.tsx` が部屋と年代記・住民・掟・設定タブを担当する。
- 部屋の上の場所チップ（`viewAreaId`）、`HakoniwaFurnitureTab.tsx`（家具タブ）、`HakoniwaDigest.tsx`（1日のまとめ。部屋の下端と年代記の先頭）、`HakoniwaAdv.tsx`（年代記の出来事を ADV 風に読む全画面表示と場面絵の生成）がある。
- 世界の違和感は上端バー（`HakoniwaWorldView.tsx`）と作成画面・設定タブのトグル、適応・名残・覚えていることは `HakoniwaResidentPanel.tsx`、物語の弧は年代記の行とまとめに出す。段階名と物語の題名は `hakoniwaLabels.ts` と i18n、記憶・名残の文はバックエンドが組み立てる。
- 掟の姿・複合の姿の生成（人数を出す確認つき）と見た目の説明の入力は `HakoniwaRulesTab.tsx`、生成は `HakoniwaContext.generateLook`。
- 明日の介入は「1日進める」の横（`HakoniwaWorldView.tsx`）、世界のメモは設定タブ、掟の相性は掟タブ、立ち絵に触れるのは `HakoniwaTouchPreview.tsx`、箱庭の中での会話は `HakoniwaChat.tsx`（ADV の枠。会話からの変身の出来事は閉じたあと部屋で再生）。
- はじまりの案内は `HakoniwaIntro.tsx`（1日目・出来事0件の世界だけ、右パネルのタブの上。閉じたことは世界ごとに localStorage）。掟の切り替え直後の反応は `HakoniwaContext.toggleRule` が一時の場面（`kind: "reaction"`、年代記に無い）として再生の列へ入れる。
- 作成画面のおまかせの住民は `HakoniwaRandomRoster.tsx`、実験テーマの選択は `HakoniwaThemePicker.tsx`（作成画面と設定タブで共用）。立ち絵の無い住民のまとめて生成は住民タブ（`HakoniwaContext.generateMissingAvatars`、1人ずつ順に）。まとめの実験テーマは `HakoniwaDigest.tsx`。
- 観察記録の通知は `HakoniwaContext.announceAchievements`（世界の応答の `new_achievements`）。実績画面の「AI箱庭」の絞り込みは `AchievementsScreen.tsx`（AI箱庭の機能フラグが OFF なら、カテゴリも件数も出さない）。
- 部屋の住民が浮いて見えないための描き方は `stage/roomStage.ts`（足の裏に合わせたぼかしの影、奥行きの縮尺 `roomLayout.depthScale`、歩くときは足元を軸に左右へ揺らす）。吹き出しの位置 `anchorRatio` も縮尺を見る。
- `HakoniwaStage.tsx` は Phaser 3.90.0 の `stage/roomStage.ts` を遅延読込する。座標計算は `roomLayout.ts`、クリック・Enter による台詞送りと Esc スキップは `useHakoniwaPlayback.ts` に分離する。
- `hooks/useTransparentImages.ts` が複数画像の単色背景除去を管理する。同梱素材は `public/hakoniwa-assets/`、文言は `i18n/{ja,en}/hakoniwa.ts`。
- ブラウザ回帰テストは `tests/e2e/hakoniwa.spec.ts`。外部生成 API は呼び出さず、モック応答と同梱画像で主要操作を確認する。

### 全体Provider

`SettingsContext` / `GameContext` / `ChatContext` の Provider value は `useMemo` で包み、Provider の再描画で消費者全員が再描画されないようにしている（新しい関数や値を value に足すときは依存配列にも加える。Biome の `useExhaustiveDependencies` が検査する）。

`main.tsx` は外側から `SettingsProvider` → `NotificationProvider` → `GameProvider` → `ChatProvider` の順に提供する。

| Context               | Hook                | 主な状態/責務                                                                                             |
| --------------------- | ------------------- | --------------------------------------------------------------------------------------------------------- |
| `SettingsContext`     | `useSettings()`     | 言語、難易度、生成プロバイダー、inpaint、履歴遡及、プレイメモ設定、複数人物、TTS、Adventure等の設定と保存 |
| `NotificationContext` | `useNotification()` | 通知キューと実績通知                                                                                      |
| `GameContext`         | `useGame()`         | Session、History、画像、stats、属性、会話復元、SessionCharacter、セッションプレイメモ                     |
| `ChatContext`         | `useChat()`         | メッセージ、入力、指示タイプ、添付、一時ID、ストリーミング、音声再生状態                                  |

### Prompt Expander専用Provider

`App.tsx` は `/prompt-expander` 配下だけを `PromptExpanderProvider` で包む（`experimentalPromptExpanderEnabled` が OFF なら `/play/new` へリダイレクト）。

`PromptExpanderContext`（`usePromptExpander()`）は PE セッション一覧/詳細、エントリ、専用設定（`GET/PUT /api/prompt-expander/settings`、生成パラメータはこの設定そのもの）、作業欄状態（参照元、指示（漫画ではあらすじ）`instructionText`・ネーム `scriptText`・プロンプト `positiveText`（生成で送る欄）・ネガの本文と拡張モード、キャラクタースロット。キャラクタープロンプトの ON/OFF は localStorage `prompt_expander_character_mode`、「LLMで作る｜直接書く」`promptInputMode` は `prompt_expander_prompt_input_mode` に保持）、`negativeExpansion`（ネガティブ欄直下のインライン結果カード。`target: positive|negative`）、`positiveOrigin`/`negativeOrigin`（「欄へ反映」した拡張のモードと指示。履歴メタデータ用。欄が空になると消える）、`pendingUsageWarn`（V5 利用上限の確認）、PE ローカルの `anlas` を持つ。正プロンプトは段階ごとに欄を分ける: 指示（あらすじ）欄の「LLMでプロンプト化」（`expandPositive("instruction")`）とネーム欄の「LLMでプロンプト化」（`expandPositive("script")`）は結果をプロンプト欄（とキャラ枠）へ直接入れ、元の欄は書き換えない。前のプロンプトは `promptUndo` に控えて「元に戻す」（`undoPrompt`）を出す。`positiveOrigin` は `{mode, instruction, source, synopsis}` で、生成の `instruction`（作った元の文）と `synopsis`（ネームから作ったときのあらすじ）になる。「あらすじからネームを下書き」（`draftScript`）はネーム欄へ入れ、前のネームは `scriptUndo`。ネガティブだけは確認カード（`expandNegative` → 「欄へ反映」`applyNegativeExpansion` ／「この内容で生成」`generateFromNegativeExpansion` ／「破棄」）を残す、下部の「生成」（`runGenerate`）は常に欄の内容をそのまま送る。`restoreEntry` は拡張ありのエントリなら指示（`synopsis` があれば あらすじ＝synopsis・ネーム＝instruction）とプロンプトをそれぞれの欄へ戻して「LLMで作る」へ切り替え、それ以外は最終プロンプトだけを戻す（seed は設定 `restore_seed`=ON のときだけ戻す）。`regenerateEntry` はエントリのプロンプト/設定のまま seed を付けずに生成する。`suggestCharacters` は欄の下書きを `input_text` として送る。設定の `confirm_before_generate` / `inherit_source_prompts` は API には残るが UI の確認トグルは無い（継承トグルは i2i セクション）。精密参照は `references`（`PromptExpanderReference[]`。参照元＋画像ごとの種別・衣装・強度・忠実度・名前・外見タグ、最大 6 枚、セッション内のみ。`addReference` / `updateReference` / `removeReference` / `clearReferences`）と設定 `use_precise_reference` から `sendableReferences`・`referenceActive`・`referenceAnlasCost`（5×枚数）・`referenceCast`（名前付きのキャラ系参照。キャラ枠 ON の `/expand` と `/manga-script` に `cast` で載る）を導き、`references[]` を生成本文に載せる。UI は `PromptExpanderReferenceList`（カード一覧、キャラ参照 2 枚以上で「強度 0.5 にそろえる」）。参照付き生成は `generate()` が `pendingReferenceWarn` で止め、`AnlasConfirmDialog` の確定（抑止は sessionStorage `prompt_expander_anlas_warn_suppressed`）後に `postGenerate` する（V5 上限ゲートとはモデル系統で排他）。背景透過は設定 `transparent_background` から `transparentActive`（漫画モード中は false）を導き `/expand` と `/generate` の両方に載せる（V4.5 の白背景指定が効かないことがあるため、設定 `transparent_emphasis`(0〜3、既定2) を透過有効時だけ `/generate` に載せる）。インペイント（部分修正）は設定 `use_inpaint` と Context の `inpaintMask`（`{dataUrl?|fromEntryId?, thumbnailUrl, label}`。セッション内のみ）から `inpaintActive`（ON かつ i2i 元あり かつマスクあり）を導き、`inpaint_mask` か `inpaint_mask_entry_id` を載せる。ベース画像は i2i 元と共用する。`regenerateEntry` は history/entry/character 参照を再送し、upload 参照は外して枚数を通知する。i2i 元が再現できるインペイントエントリは `inpaint_mask_entry_id` で同じマスクを再送する。`restoreEntry` は透過の印を戻し、参照付きエントリなら参照トグルだけ ON にする（参照画像と画像ごとの設定は i2i 元と同じく復元しない）。インペイントエントリは `use_inpaint` を ON にし `inpaintMask={fromEntryId}` を戻す（マスクはサーバー保存なので復元できる）。`uploadImage` とピッカーは `target: source|reference` で入れ先を切り替える（reference は一覧へ足す。キャラクターの立ち絵はプリセット ID・名前・外見タグ付きの kind=character で足す）。通常ゲームの Context や `useGameSSE` には統合しない。

### キャラチャット専用Provider

`App.tsx` は `/talk` 配下だけを `CharacterChatProvider` で包む。案内役の「おすすめのプレイ」は `requestPlayProposal()`（定型文を `request_play_proposal: true` で送る）と `startProposedPlay(proposal)`（`GameContext.startNewSession` → `ChatContext.clearMessages` → `setInstructionType` / `setInputText`。最初の指示は送信しない）で、Provider が `GameProvider` / `ChatProvider` の内側にあるため `useGame()` / `useChat()` を直接使う。`CharacterChatContext`（`useCharacterChat()`）は `threads` / `activeThread`（`messages` 込み）/ 送信中の `sending` / `phase`（plan → search → reply → portrait → memory。search は Web 検索・天気を調べる手番だけ）/ ストリーミング中の `draft` / `pendingInput` / `portraitBusy` / `error` と、`refreshThreads` / `openBase`（案内役キャラ「セレナ」。冪等）/ `openAdventure(runId)`（TSF シナリオの攻略対象。run ごとに 1 件）/ `setAdventureAppearance(mode)` / `avatarFailed`（3D モデルの読込失敗）/ `createFromSource(selection)`（`AdventureSourceSelection` をそのまま受ける）/ `loadThread` / `deleteThread` / `submitMessage`（SSE を state へ反映し、確定したキャラの発言を返す。送信ボディに設定の `characterChatWebSearchEnabled` / `characterChatWeatherEnabled` を `use_web_search` / `use_weather` として載せる。`cost` は `SettingsContext.addTotalCost`）/ `setAppearanceFromSource` / `regeneratePortrait` を持つ。通常ゲームの Context には統合しない。

### Adventure専用Provider

`App.tsx` は `/adventure` 配下だけを `AdventureProvider` で包む。

`AdventureContext` は Run/Template、activeRun、セットアップ生成、ターン/画像ストリーム、フェーズ、エラーを管理する。トークンごとに更新される逐次ナラティブだけは別 Context に分け、`useAdventureStreamingNarrative()` で読む（`useAdventure()` の value はトークンで変わらない）。`narrativeSettled` は手番ストリームの本文（`narrative_done`）が確定したかで、3D モデル表示中の先読み読み上げと行動パネル進捗（`quietStage`）の切替に使う（`turn` 到着後も保持し、ストリーム終了で false）。直前に開いた run ID は `lastRunId`（`utils/adventureLastRun.ts`、localStorage `adventure_last_run_id`）として公開し、Hub の再開バナーと SideMenu の「直前のシナリオへ」が参照する。通常ゲームの `GameContext` や `useGameSSE` に統合しない。3D モデル(VRM)は `avatarModels` / `refreshAvatarModels`（Provider マウント時に `GET /api/avatars`）と `companionAvatarFailed` / `setCompanionAvatarFailed`（読込失敗で立ち絵へ戻す。run や割当が変わるとリセット）を持ち、`performSubmitTurn` はアバター表示中に `generate_partner_portrait:false` を送る。

## 主な設定境界

`SettingsContext` の追加機能は既定値と保存先を確認して変更する。

- `adventureEnabled`: Adventure 画面・BGM テスト・メニュー項目・Prompt Expander の「TSFシナリオへ」のゲート。既定 ON。v0.9.0 で Experimental から設定画面の「TSFシナリオ」セクションへ昇格（旧 `experimentalAdventureEnabled` と、常時表示になったエンディングの旧 `experimentalEndingEnabled` は `loadInitialState` で読み捨てる）。遊び方ガイドのカードは残す
- `experimentalPromptExpanderEnabled`: Prompt Expander画面とメニュー、WelcomeScreen/Adventureピッカーの「Prompt Expander」入口のゲート
- `experimentalCharacterChatEnabled`: キャラチャット画面（`/talk`）とメニュー項目のゲート。既定 OFF。遊び方ガイドにもカードがある
- `characterChatWebSearchEnabled` / `characterChatWeatherEnabled`: キャラチャットの案内役キャラ（セレナ）が Web 検索・天気を使うか。既定 OFF で localStorage のみ（DB 列は無い）。設定画面の `CharacterChatRealWorldSettings` がトグルを出し、`GET /api/settings/user` の `web_search_configured` / `weather_configured` が false なら「ON にしても効かない」説明文を添える
- `playMemoryEnabled`、`playMemorySystemEnabled`、`playMemoryUserEnabled`: セッションプレイメモ
- `historyLookbackCount`、`historyLookbackTargets`: 指示タイプ別の履歴遡及
- `respectClothingLayers`: 衣装レイヤー可視性。既定OFF
- `enableMultiplePeople`: 複数人画像生成
- `multiCharacterPanelEnabled`: SessionCharacterのプロンプト反映
- `adventureEnableCompositeScene`: Adventureの背景/人物合成初期値
- `novelaiImageModel` / `novelaiCuratedImageModel`: NovelAI画像モデル選択（NSFW用/非NSFW用、バックエンド永続）。選択肢と `isV5ImageModel` は `constants/novelaiImageModels.ts`。実効モデルとV5判定は context value の `effectiveNovelaiImageModel` / `isNovelaiV5Active` で取得する（V5時: 精密参照UIを無効化、`character_references` 不送信、`NovelaiUsageBar` で利用上限表示、使い切り時は生成前に確認ダイアログ）
- `anlasBalance.usage`: NovelAI V5 の利用上限（SSE `anlas` イベントと `/api/game/anlas` に同梱）
- `tts*`: AivisSpeech設定
- `memoryText`: ユーザー単位の長期メモリ本文

## Storage

`utils/storage.ts` の `readStorage` / `writeStorage` / `removeStorage` / `readStorageFlag` / `writeStorageFlag`（`kind` は "local" | "session"）が localStorage / sessionStorage への唯一の窓口。使えない環境（プライベートモード等）でも例外を出さず null / false を返す。React の状態と同期する値は `hooks/usePersistedState`、命令的な旗（Anlas 警告の抑止、セッション ID、/health のキャッシュ等）はヘルパーを直接使う。`utils/*Preferences.ts` 系の小さな設定モジュールは従来どおり自前で読み書きしている。

## Hook

| Hook                  | 目的                                                                                                                                                                                                                                                            |
| --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `usePersistedState`   | `useState` 互換で値を localStorage / sessionStorage に保持（初期化時に読み、更新時に書く。`serialize` / `deserialize` で形式を指定。不正値は初期値へ）。開閉状態や ON/OFF の好みはこれを使い、コンポーネント内で `localStorage` を直接触らない |
| `useAttributePresets` | 属性プリセット（localStorage `attribute_presets`）の一覧・保存・削除。`useSyncExternalStore` で右パネルと人物パネルの表示を同時に更新し、他タブの `storage` イベントも反映。`loadPresetAttributes(preset, addAttribute)` で順に追加 |
| `useAttributeInput`   | 属性の追加・編集（元の属性を削除して置換）・削除の入力状態。右パネルと人物パネルで共通 |
| `useSSE`              | GET/POST SSEの解析、停止、エラー処理                                                                                                                                                                                                                            |
| `useGameSSE`          | 通常ゲームSSEを4つの全体Contextへ接続                                                                                                                                                                                                                           |
| `useGallery`          | ギャラリーの検索、ページング、削除                                                                                                                                                                                                                              |
| `useInfiniteScroll`   | IntersectionObserverによる追加読込                                                                                                                                                                                                                              |
| `useTransparentImage` | 透過画像の読込とフォールバック（表示中は blob URL を retain/release で保持）                                                                                                                                                                                                                                 |
| `usePreciseReferenceFiles` | 精密参照画像ファイルの検証（PNG/JPEG/WebP・10MB・最大6枚）と DataURL 変換、`SettingsContext.addPreciseReference` への追加。RightPanel のドロップゾーンと GamePlayScreen の画面全体ドロップが共用。`PRECISE_REFERENCE_SECTION_ID` はスクロール先の DOM id |
| `useWindowFileDrop` | 画面全体（window）へのファイルドロップ検知。ファイルを含むドラッグ中だけ true を返し、drop を `onFiles` に渡す（個別ドロップゾーンが preventDefault 済みなら二重処理しない）。表示は `components/ui/FileDropOverlay`（薄グレー＋アップロードアイコン、pointer-events なし）と組で使う |
| `useAdventureBgm`     | Adventure BGMのループ再生、fade、autoplay/404対応。キー→URL対応はマウント時に `GET /api/adventure/bgm` で取得（未知キーは既定曲へ）。mute/volumeの永続化は `utils/bgmPreferences.ts`(localStorage `adventure_bgm_prefs`)へ集約し、BGMテスト画面と音量を共有する。`setDucked` でセリフ読み上げ中に音量を下げる |
| `useAdventureVoice`   | Adventure(romance)のセリフ読み上げ。AivisSpeech で合成した音声を専用 Audio で再生し、古い合成結果はリクエスト id で捨てる。ON/OFF・音量は `utils/voicePreferences.ts`(localStorage `adventure_voice_prefs`、既定OFF・音量50%)。グローバル `ttsEnabled` と話者が無ければ no-op。`getLevel()` は `utils/voiceLevelMeter.ts`（モジュール共有の AudioContext + AnalyserNode。running でないうちは接続せず pointerdown/keydown の resume 後に接続）の音量 0..1 で、3D モデルの口パクに使う |
| `useAdventureNarration` | `useAdventureVoice` を包み、いつ何を読むかを決める。読み上げ(0) 3D モデル表示中は本文ストリームの確定行を逐次 `appendSegments`（先読みした手番番号を控える）、(1) 新しい手番の到着で攻略対象のセリフ（先読み済みは読まない）、(2) トークの返答確定でその返答。戻り値は `UseAdventureVoiceResult` そのまま |
| `useAdventureSpeechInput` | キャラチャットの音声入力（かつては Adventure のトークモード）。`useSpeechInput` を包み、暫定テキストを入力欄へ流し込み、確定で置き換え、自動送信（`utils/speechInputPreferences.ts`、既定 OFF）なら `onSubmit`。読み上げ中とトークモード離脱で聞き取りを止め、開始前に読み上げを止める |
| `useAdventureFrameNavigation` | `buildStageFrames` の結果と、ステージの閲覧位置（`selectedFrameIndex`、null は最新）・ライトボックスの位置とタブ（`lightboxIndex` / `lightboxView`）。手番到着で最新へ戻す effect、`goToFrame`（ターンストリップ用）、`openLightboxFrame`（タブ選択を引き継ぎ、無いタブはシーンへ）を持つ |
| `useAdventureStagePortraits` | ステージと主人公ドックに出す白抜き済み立ち絵 4 種（`useTransparentImage` × 4、`PORTRAIT_ALPHA_OPTIONS`）。ステージ用は表示中フレームに追従し、ドック用は常に最新 |
| `useConversationStream` | 会話のみ(chat/stream)の送信。SSE をストリーミング表示し、会話 ID を確定して conversationHistory へ積む。play_memory_update の通知も扱う |
| `useTransformRequest` | 変身(dress_up / reality_alter / action / image_only)の送信前処理。NovelAI のマスク・i2i・精密参照オプションを組み立て、V5 利用上限使い切りと精密参照の Anlas 追加消費は AnlasConfirmDialog で確認してから `onTransform`。`resolveTransformKinds` で transformation_type / instruction_type を決める |
| `useRestoredChatMessages` | セッション復元時に history + conversationHistory を時系列で統合して setMessages(初回のみ)。?historyId= の遷移でスクロールと画像移動。`resetRestoration` で再構築を許可 |
| `useFeelingMessages` | 心境テキストのストリーミング表示と確定、周囲状況画像の紐づけ |
| `useNanogptStatus` | NanoGPT の利用状況の取得（10 秒ごと・タブ表示中・NanoGPT を使う構成のときだけ）、料金の積み上げ（localStorage `nanogpt_cost_totals`）、まとめて生成する前の確認 `confirmImageBatch(count, { upTo })`。`SettingsProvider` が呼び、`useSettings().nanogpt` で渡す。表示用の整形は `useNanogptUsageView`、モデルの選択（設定画面「NanoGPT」と通常プレイの右パネル）は `useNanogptSettings`。選んでいるモデルの ID は `SettingsContext` の `nanogptTextModel` / `nanogptImageModel` が正で、保存後に `syncNanogptStatus` で映す |
| `useMessageEditDelete` | メッセージ削除(履歴付き / 会話のみ)と「修正して再生成」(最新履歴削除 → 指示と種別を入力欄へ戻し再同期)。確認ダイアログの状態も持つ |
| `useSessionExport` | チャットのエクスポートメニュー(clipboard / md / csv / json / novel / 画像同梱 zip の進捗) |
| `useAdventureDrawPreferences` | 立ち絵を毎ターン描くかの好み（主人公 / 攻略対象、localStorage `adventure_draw_*_every_turn`）。Hub と Play で共有し、`AdventureContext.submitTurn` が同じキーを読む |

## APIモジュール

すべての `apis/*` は `utils/http.ts` を経由する。`requestJson(url, init?, { fallbackMessage? })` が fetch と JSON 取得、非 2xx → `ApiError`（`status` / `code` = FastAPI の `detail.code`）、204 → undefined を担い、`jsonInit(method, body)` が JSON ボディ付き RequestInit を作る。blob やストリームを返す関数は `apiErrorFromResponse(response)` で同じ `ApiError` を投げる。UI は `instanceof ApiError` と `code` で分岐する（Prompt Expander の `memory_empty`、アバターの `invalid_vrm` 等）。SSE の読み取りは `utils/sse.ts` の `readSseEvents(response.body)`（`event:` / `data:` を chunk 境界に関係なく組み立てる非同期イテレータ）を使い、`apis/adventure.ts` のターン/画像/トークと `GamePlayScreen` の会話ストリームが共用する。`hooks/useSSE` は通常ゲームの SSE 専用（中断・エラー処理込み）で据え置き。


| ファイル                  | 主な公開操作                                                     |
| ------------------------- | ---------------------------------------------------------------- |
| `apis/game.ts`            | プロンプトプレビュー、指示候補、立ち絵、削除、履歴分岐、セッション取得/復元/終了、キャラクター一覧、属性、プレイメモ（GameContext は raw `fetch` を持たない） |
| `apis/adventure.ts`       | Template/Run CRUD、セットアップ、ターン/画像SSE、設定、URL正規化 |
| `apis/characters.ts`      | SessionCharacter、主人公確保、Preset、人物タグ                   |
| `apis/favorites.ts`       | お気に入り一覧、追加、ラベル変更、削除、toggle                   |
| `apis/gallery.ts`         | セッション/履歴、フレーム、詳細、削除、要約、エクスポート        |
| `apis/memory.ts`          | ユーザーメモ本文、生成ジョブ、状態、取消、分析DL                 |
| `apis/settings.ts`        | セルフプロフィール生成/保存/取得、ユーザー設定 `fetchUserSettings` / `updateUserSettings(差分)`、アプリ設定 `fetchAppSettings` / `updateAppSettings`（SettingsContext は raw `fetch` を持たない） |
| `apis/system.ts`          | `/health`（API_BASE 外の互換エンドポイント）からプロバイダー構成を取得。`ImageProvider` 型と `parseImageProvider` もここ |
| `apis/nanogpt.ts`         | NanoGPT の利用状況 `fetchNanogptUsage(force)` とモデル一覧 `fetchNanogptModels` |
| `apis/speechSynthesis.ts` | AivisSpeech導入、起動、話者、合成                                |
| `apis/anlas.ts`           | NovelAI Anlas残高                                                |
| `apis/promptExpander.ts`  | PE 設定/セッション/エントリ/アップロード/拡張/生成/キャラ提案、`promptExpanderImageUrl` |
| `apis/characterChat.ts`   | キャラチャットのスレッド一覧/案内役スレッド/作成/取得/削除、姿の差し替え、発言と立ち絵描き直しの SSE（`readSseEvents`。`CharacterChatStreamEvent`）、`characterChatImageUrl` |
| `apis/avatars.ts`         | 3D モデル(VRM)の一覧/アップロード(唯一の `FormData` 送信。`uploadAvatarModel(file, {name?, characterName?, variantLabel?})`)/更新 `updateAvatarModel(id, {name?, character_name?, variant_label?})`（`renameAvatarModel` はその包み）/削除、`avatarModelFileUrl`、`AvatarApiError.code`（`invalid_vrm` / `file_too_large`）、一括分類 `autoClassifyAvatarModels`（`POST /auto-classify`）。衣装差分の表示補助 `groupAvatarModels`（キャラクター別、未分類は末尾、グループ内は差分ラベル順）/ `avatarVariantLabel` / `classifyAvatarFilename`（backend の規則のミラー。編集フォームの事前入力用） |

## 共通 UI（`components/ui/`）

- `ConfirmDialog`: 確認ダイアログの共通部品（`title` / 本文 `children` / `confirmLabel` / `cancelLabel` / `onConfirm({doNotShowAgain})` / `onCancel`。`doNotShowAgainLabel` でチェック欄、`busy` で処理中の無効化、`dismissible` でオーバーレイ・Escape キャンセル、`confirmDisabled` で確定だけ無効化）。ボタンは左キャンセル・右確定。CSS は `confirm-dialog*`。画面ごとにモーダルをインライン実装しない
- `AnlasConfirmDialog`: Anlas 追加消費の確認（`gameplay.anlas*` の見出し・文言と抑止チェック）。通常ゲームの精密参照 / V5 上限、Adventure の開始・ターン・V5 上限、Prompt Expander の精密参照 / V5 上限で共用。抑止の保存先（sessionStorage キー）は呼び出し側
- `ImageBatchConfirmDialog`: NanoGPT で 1 回の操作が 2 枚以上の画像を生成する前の確認（`gameplay.imageBatch*`。抑止は sessionStorage `nanogpt_image_batch_confirm_suppressed`、残りを超えるときは抑止していても出す）。`main.tsx` の `ImageBatchConfirmHost` が 1 か所で描画し、呼び出し側は `useSettings().nanogpt.confirmImageBatch()` の結果を待つ（箱庭の `guardImageGeneration`、Adventure の `submitTurn` / `startOpening`、キャラチャットの `generateExpressions`）。すでに枚数を出している確認ダイアログ（箱庭の住民タブ・掟タブ・設定タブ）は `components/nanogpt/NanoGptBatchQuota` で今日の残りの行を足し、`{ batchConfirmed: true }` を渡して確認を重ねない
- `components/nanogpt/NanoGptUsageBar`: NanoGPT の今週の入力トークン・今日の画像の残り・料金の表示。`MainLayout` の本文の上端に 1 か所だけ置く（Adventure のプレイ画面も同じ帯で、HUD には重ねて出さない）。NanoGPT を使わない構成では何も描画しない。画像の残りと枠切れの知らせは、絵を NanoGPT で描く構成（`nanogptImageInUse`）のときだけ出す
- `components/nanogpt/NanoGptResetCostConfirm`: 料金の表示を 0 に戻す前の確認。戻すボタンを置く場所（上端の帯・設定画面「NanoGPT」）で共用する
- `components/ApiKeyConsentGate`: API キーの利用への同意（NovelAI・NanoGPT）。`main.tsx` に 1 か所だけ置き、`useSettings().configLoaded`（`/health` とユーザー設定の読み込みが成否を問わず済んだ）まで何も出さない。NovelAI は絵を NovelAI で描く構成と `/prompt-expander` で、`useSettings().novelaiConsent`（`hooks/useNovelaiConsent`。求める範囲は `novelaiConsentScope`: 文章が NanoGPT なら `imageOnly`、ほかと Prompt Expander は `all`）の範囲が足りないときに出す。NanoGPT は文章か画像を NanoGPT で生成する構成（`nanogpt_image_in_use` / `nanogpt_text_in_use`）と、補助の文章を NanoGPT にしたとき（`auxOnly`）。設定ファイルで決まる範囲で両方とも未同意なら、提供元ごとのアコーディオンにまとめた `ApiKeyConsentCombinedModal` を 1 つだけ出す（キャンセルは両方を断る）。補助の文章だけの同意は単独で先に出し、断ると補助の文章を既定へ戻す。同意は localStorage `novelai_api_key_consent`（`imageOnly` / `all`）と `nanogpt_api_key_consent`（`auxOnly` / `textOnly` / `all`）に範囲つきで保存する（`components/apiKeyConsentStorage`）。同意するまで `useNanogptStatus` は利用状況を読まず、`useNovelaiAccountCheck` はプランを確かめない
- `components/attributes/AttributePresetSaveDialog`: 属性プリセット名の入力ダイアログ（右パネル / 人物パネル共用）

## UI構成

```text
components/
  GamePlayScreen.tsx          通常ゲームのプレイ画面の編成(送信の振り分け: 会話 → useConversationStream / 変身 → useTransformRequest、お気に入り、画像ナビゲーション、インペイント/プレビュー/周囲画像のモーダル)。チャット欄の復元は useRestoredChatMessages、心境メッセージは useFeelingMessages、削除/修正は useMessageEditDelete(+ chat/MessageEditDeleteDialogs)、エクスポートは useSessionExport(+ chat/ChatExportHeader)、Anlas 残高バーは AnlasBar に分けている。NovelAI 選択時は画面全体への画像ドロップを window で受けて精密参照画像へ追加し（ドラッグ中は薄グレーのオーバーレイ）、`setPanelOpen(true)` で右パネルを開いてから精密参照セクションへ scrollIntoView。V5 実効時はオーバーレイに利用不可の説明を出し追加しない
  ImagePreviewModal.tsx       履歴画像と対応テキストのプレビュー
  HistoryPanel.tsx            履歴ナビゲーション
  InpaintModal.tsx            マスク編集
  SessionListModal.tsx        セッション一覧/復元
  NovelaiUsageBar.tsx         NovelAI V5利用上限バー(HUD/設定パネル/設定画面共用、表示可否は親が判断)
  session/BranchSessionDialog.tsx

  chat/
    WelcomeScreen.tsx         キャラクター/モード選択
    ChatInput.tsx             指示と送信タイプ選択、添付
    ChatMessageList.tsx       メッセージ一覧
    ChatMessage.tsx           表示、削除、音声操作
    AudioControlBar.tsx       TTS再生

  layout/
    MainLayout.tsx            サイドバー・右パネルの枠(開閉トグル `.main-layout__toggle-right`)
    RightPanel.tsx            通常プレイの右パネル。表示条件と並び順だけを持ち、中身は rightPanel/ 配下(AivisEngineSection / AttributesSection / ClothingLayersSection / NovelaiSettingsSection(+ PromptBuilderPanel / PreciseReferencesPanel) / NanoGptSettingsSection(画像の生成元が NanoGPT のときの文章モデル・画像モデルの選択。文章だけ NanoGPT の構成(`nanogptTextInUse`)では文章モデルだけを出し、NovelAI のテキストモデルの欄は出さない。選択欄は設定画面と共用の components/nanogpt/NanoGptModelSelect) / PromptPreviewSection / LanguageSection / SettingsSummarySection)。状態は hooks の useAivisEngine / usePromptBuilder(localStorage `prompt_builder`、`composePromptBuilderText`) / usePromptPreview / usePreciseReferenceDropZone

  adventure/
    AdventureScreen.tsx       /adventure（Hub）と /adventure/:runId（Play）の切り替えと CSS の読み込みだけ
    AdventureHub.tsx          セットアップ画面（開始素材・シナリオ・オプション・保存済み Run 一覧）
    AdventurePlay.tsx         プレイ画面の編成（run の読込・送信 submit・キーボード操作・モーダル開閉・進捗セグメント・3D モデルの表情/身振りキー・「トーク」→ `openAdventureCharacterChatThread` → `/talk/:threadId`）。描画は以下へ委譲し、子は共有状態を `useAdventure()` / `useSettings()` から直接読む。派生値は `utils/adventureSceneView.ts` の `buildAdventureSceneView` で 1 回だけ求め `scene` として渡す
    AdventureHud.tsx              HUD（HudTile・Day/好感度/所持金/利用上限/Anlas/API料金・チップ列・ポップオーバー: 持ち物 / 口調 / BGM / 進行目標 / 世界ルール / 手掛かり）。`AdventureHudPanel` 型を export
    AdventureProtagonistDock.tsx  左レールの主人公ドック（最新の外見・服装、romance は攻略対象も）
    AdventureStage.tsx            画像ステージ（背景/合成・立ち絵・3D モデル `avatar` props・進捗オーバーレイ・過去閲覧バナー・立ち絵失敗の再試行・↻・⚙・AdventureBgmControl）。画像設定ポップオーバーは children
    AdventureImageSettingsPopover.tsx  ⚙ の中身。run 設定（`updateSettings`: モデル上書き・持ち物・対面会話・3D モデル・精密参照・合成）とブラウザ単位の好み（立ち絵を毎ターン描く）
    AdventureImageOptionRows.tsx  Hub と Play で共有する行部品 `AdventureToggleRow`（`adventure-precise-toggle` の見出し+説明+スイッチ）/ `AdventureImageModelPicker` / `AdventureTurnEstimate`（所要時間と「テキストのみ」告知）
    AdventureMessageBox.tsx       メッセージ窓（メタ行の 🔊/据え置き案内/持ち物の変化/ログ/非表示、行動、本文 `AdventureScriptText`、行動パネル: 選択肢再生成・進捗・選択肢・romance 行動ボタン（先頭の「トーク」はキャラチャットへ移動）・`AdventureFreeInput`、またはエンディング）
    AdventureFreeInput.tsx        常設の自由入力欄（🎤 と自動送信はキャラチャット側にある）
    AdventureScriptText.tsx       台本形式(名前「セリフ」)の本文を話者ラベル付きで描く
    AdventureResultOverlay.tsx    終了時のリザルトカード（`useTransparentImage` で白抜きした立ち絵、進行目標、ログ/リプレイ/戻る/エピローグ）
    AdventureLogDrawer.tsx        ログドロワー（全文の読み返しとターンストリップ。開いた時と手番追加で末尾へスクロール）
    AdventureFramePreviewModal.tsx フレームのライトボックス（`ImagePreviewModal` に概要/シーン/背景/立ち絵/攻略対象のタブと手番の詳細を載せる。合成プレビュー用の白抜きはここで行う）
    AdventureScenarioPickerModal.tsx  作品／プレイ済みシナリオの選択モーダル（Hub から開く）
    AdventureSessionPickerModal.tsx   開始素材（セッション / 履歴 / お気に入り / Prompt Expander）の選択モーダル。CSS は同名の .css をモーダル自身が import する（キャラチャットの Hub / Room でも使うため AdventureScreen.css から切り出した）
    AdventureAvatarOptions.tsx        3D モデルの選択肢と衣装差分ヒント（Hub / Play 共有）
    AdventureImagePromptModal.tsx
    AdventureGiftShopModal.tsx    romance のギフト購入（gift_id 送信）
    AdventureAttributeModal.tsx   romance の属性付与（現実改変プレフィックス組み立て）
    AdventureInventoryPanel.tsx   持ち物システムの HUD ポップオーバー中身（所持品と capabilities ごとの 渡す/使う/着る・脱ぐ/捨てる → submitTurn("item_action")。ログ文言の整形 formatInventoryLogEntry / formatInventoryEvents / formatInventoryActor と React key 用 keyedInventoryEntries を export し、メッセージ窓のメタ行とライトボックスでも使う）
    AdventureBgmControl.tsx       サウンドボタン(♪)+ポップオーバー。BGM(mute/volume)とセリフ読み上げ(ON/OFF・音量・状態・停止。TTS無効時は disabled+案内)を並べる。再生は useAdventureBgm / useAdventureVoice
    avatar/CompanionAvatarStage.tsx  対面会話モードの 3D モデル(VRM)ステージ。攻略対象 <img> の代わりに `.adventure-stage__frame` 内へ置く(default export、`React.lazy` で three.js を別チャンクに)。canvas はエンジンごとに動的生成(開発モードの二重 effect で Context Lost を拾わないため)
    avatar/vrmAvatarEngine.ts        React 非依存の描画エンジン(three + @pixiv/three-vrm)。読込・待機姿勢(ボーンの実方向から回転軸を求めて腕下ろし・肘曲げ・指の握り。VRM 0.x/1.0 の向き差を吸収。`restPose="clasped"` のときだけ、rest の寸法を測って 2 ボーン IK で手の位置を解き、手のひらの向きも前腕のひねりで揃えて待機姿勢へ slerp で重ねる。親指は人差し指側へ寄せる。`setRestPose` で読込済みモデルにも即反映)・外接ボックス基準の上半身フレーミング・呼吸/揺れ・まばたき・視線・音量口パク・表情クロスフェード・手続き的ジェスチャー・dispose
    avatar/avatarMotion.ts           three 非依存の純関数(ジェスチャーのキーフレーム表、idlePose、待機姿勢の関節角 ARM_REST/FINGER_CURL と tiltTowards、手を体の前で重ねる目標位置 claspTargets(手首は左右へ振り分け、右手だけ手前。手のひらは claspPalm で体側)と 2 ボーン IK solveArmIk(腕を動かす身振りの間は claspHold で関節角の姿勢へ戻す)、mouthWeightsFromLevel、blink)。vitest 対象

  characterChat/
    CharacterChatScreen.tsx     /talk（Hub）と /talk/:threadId（Room）の切り替えと CSS の読み込みだけ
    CharacterChatHub.tsx        `.character-chat` 自身が overflow-y: auto のスクロール領域（MainLayout の content は overflow: hidden。横幅上限は左右 padding で中央寄せ）。セレナカード（「セレナと話す」→ openBase）、「セッションから作る」（AdventureSessionPickerModal → createFromSource）、スレッド一覧（絞り込みチップ すべて/案内役/セッション/シナリオ = 件数付き・localStorage `character_chat_thread_filter`・一覧表示時に選択中チップへフォーカス。案内役を先頭に、サムネ・名前・最終メッセージ・更新日・kind チップは行末・削除はギャラリー式アイコン + ConfirmDialog）
    CharacterChatRoom.tsx       会話画面の編成。Adventure の対面会話モードと同じ ADV 風: 全画面ステージ（CharacterChatStage）の中央にキャラクターを大きく置き、下端に CharacterChatMessageBox（最新の 1 往復 + 入力欄 CharacterChatInput）、上端の薄いバーに 一覧へ戻る（adventure 種で run が生きていれば「シナリオへ戻る」も並べる。Adventure の「トーク」からも一覧からも来るため）/ 名前 / 「姿」メニュー（CharacterChatAppearanceMenu。姿を変更 → picker → setAppearanceFromSource（「立ち絵を生成する」ON なら続けて regeneratePortrait）/ 立ち絵を描き直す / 最初の姿に戻す → resetAppearance）/ 🔊 サウンド / 「ログ」/ 削除。Hub で「立ち絵を生成する」ON で作ったスレッドは、開いた時点で `takePendingPortrait` が真なら 1 回だけ regeneratePortrait。右パネルは CharacterChatInfoPanel。過去ログと情報は右の CharacterChatLogDrawer。読み上げは useAdventureVoice（既定 OFF。返答確定時に `chat:{messageId}` キーで読む）、音声入力は useAdventureSpeechInput をそのまま再利用。3D モデルは `thread.avatar.url`(全種類)で `CharacterChatStage` に置き、「姿」メニューの「3Dモデル (VRM)」(自動 / 2D 立ち絵 / 登録済みモデル一覧 = `listAvatarModels` をメニュー初回展開時に取得)→ `setAvatar` → `PUT /avatar`。`appearance_updated` イベントは外見タグだけ差し替えて通知。3D モデルの待機姿勢は案内役キャラ(`kind=="base"`)だけ `restPose="clasped"`(手を体の前で重ねる)で渡し、他は既定の relaxed
    CharacterChatStage.tsx      全画面ステージ。adventure 種で run に 3D モデル(VRM)があれば `CompanionAvatarStage`（lazy）を同じ枠に置き、表情・身振りは最新のキャラ発言 meta、口パクは useAdventureVoice の音量・viseme。`appearance.portrait_kind === "standing"`（生成した立ち絵）だけ useTransparentImage で白抜きして中央に立たせ、素材からコピーした場面画像は枠付きで素通し。画像が無ければ配置パスの案内と「立ち絵を生成」。将来の 3D モデル(VRM)はこの枠へ差し替える
    CharacterChatMessageBox.tsx ADV 風メッセージ窓。最新の自分の発言（メタ行に小さく）とキャラの返答だけを出し、送信中はストリーミング中の返答とキャレット、phase 別のスピナー付き進捗。調べたことのメタ・「姿が変わりました」バッジ・🔊 再読み上げ。入力欄は children でドッキング
    CharacterChatProposalChip.tsx 案内役の部屋だけ、入力欄の上の段（`CharacterChatInput` の `toolbar`）に常設する「おすすめのプレイを聞く」。定型文を `request_play_proposal: true` で送る（送信中は無効）
    CharacterChatPlayProposalCard.tsx 返答の `meta.play_proposal` の提案カード（テーマ・理由・キャラクター・最初の指示を全文表示）。メッセージ窓（最新の返答。表示中は Room が `character-chat-room--with-proposal` で窓を高くする）とログドロワーに出し、「このキャラクターでプレイを始める」で `startProposedPlay` → `/play/{id}`。返答の処理中と、自分自身モードで自プロフィールが無いときは無効
    playProposal.ts             `toPlayProposal(meta)`: `kind: "play"` 以外や形の崩れた提案を null にする（後の版の `adventure` 等にはカードを出さない）
    CharacterChatLogDrawer.tsx  ログドロワー（右に重ねる）。CharacterChatThread で全文（🔊 再読み上げ付き）
    CharacterChatAppearanceMenu.tsx 「姿」ポップオーバー: adventure 種では先頭に シナリオの姿に合わせる / 攻略対象の立ち絵を使う / 場面の画像を使う（サムネイル付き）/ 場面の画像から立ち絵を描く（NovelAI なら精密参照トグル → AnlasConfirmDialog、抑止は sessionStorage `character_chat_anlas_warn_suppressed`）。続けて 姿を変更 / 立ち絵を描き直す / 最初の姿に戻す（`can_reset_appearance` が偽なら disabled + 理由）と「立ち絵を生成する」トグル（`hooks/useCharacterChatPortraitPreference`、localStorage `character_chat_generate_portrait`、既定 OFF。Hub の「セッションから作る」と共有）
    CharacterChatInfoPanel.tsx  MainLayout の右パネル（開閉は localStorage `character_chat_info_panel_open`、既定 開）。ユーザーメモリ（`SettingsContext.memoryText`。未取得なら `loadMemoryText`）・会話の要約・セッション由来キャラのセッション概要（`thread.persona`: 最終プレイ日・変身回数・心理段階と数値・PlaySummary の称号/要約・服装・属性・経緯・プレイメモ）・姿（出どころ・説明・外見タグ）
    CharacterChatThread.tsx     メッセージ一覧（ログドロワー内。仮吹き出し・下書きのキャレット・phase 別のスピナー付き進捗・調べたことのメタ行（`CharacterChatCitations`。Web 検索は送った検索語と出典リンク。利用規約で見送ったものは「見送り」と送らなかった検索語）・「姿が変わりました」バッジ・🔊 再読み上げ）
    CharacterChatInput.tsx      入力欄（送信中も無効化しない。🎤 と自動送信は adventure.mic.* の文言を共用）
    CharacterChatSoundControl.tsx 🔊 ポップオーバー（読み上げ ON/OFF・音量・速度・状態。TTS 無効時は disabled + 案内）
    CharacterChatScreen.css     BEM `character-chat__*`

  bgm/
    BgmTestScreen.tsx         BGMカタログ全曲の一覧と試聴(単発再生、fade/loopなし)

  promptExpander/
    PromptExpanderScreen.tsx        セッション一覧/作業画面、Anlas・V5利用上限。NovelAI の同意は ApiKeyConsentGate が出し、同意（範囲 `all`）が済むまで画面を `inert` にする。作業画面ではヘッダーに「← 一覧へ戻る」（`ROUTES.PROMPT_EXPANDER` へ navigate）と現在のセッション名を出す。設定は MainLayout の rightPanel（開閉は localStorage `prompt_expander_settings_panel_open`）。レイアウトは `.prompt-expander__scroll`（本文がスクロール）＋ `.prompt-expander__control-bar`（スクロールしない下端）の2段。sticky は使わない（workspace が align-items:start の grid のため吸着範囲がコンポーザ列に縛られる）
    PromptExpanderControlBar.tsx    画面下端の常時表示コントロールエリア。現在値チップ（モデル/サイズ/透過/漫画/インペイント/精密参照）、「すべて開く／すべて閉じる」、生成中の進捗、生成ボタン＋`+N Anlas`＋無効理由。生成ボタンはここだけに置く（コンポーザ内には無い）
    PromptExpanderSessionList.tsx   PEセッションの作成/改名/削除/一覧
    PromptExpanderSection.tsx       アコーディオン見出し（aria-expanded、右側ツールバー枠）。開閉は hooks/usePersistedSectionState（localStorage `prompt_expander_sections_open`）
    PromptExpanderDeleteButton.tsx  削除用アイコンボタン（ギャラリー同様ゴミ箱アイコン、ホバーで赤）。削除を赤塗り/赤枠のテキストボタンにしない
    PromptExpanderProgress.tsx      処理中表示（スピナー＋情報色ブルーの帯＋下端の不確定バー）。プロンプト化中と画像生成中で共用。警告色/アクセント色は使わない
    PromptExpanderComposer.tsx      セクション順: 生成パラメータ（末尾に「画像の背景を透過」スイッチ。無効化せず V5 / V4.5 / 漫画モードで説明文を切替）→ 漫画 → プロンプト（先頭に「LLMで作る｜直接書く」、指示（あらすじ）→ ネーム（漫画のとき）→ プロンプト → ネガティブの欄。各欄右上にその欄から次の段階を作るボタン、プロンプト欄に「✨提案」・お気に入り）→ キャラクタープロンプト → i2i設定 → インペイント（部分修正。既定OFF。i2i 元と同じ画像を使い、「マスクを編集」で `PromptExpanderInpaintModal` を開く。強度/ノイズは i2i 設定を流用）→ 精密参照（V4.5 系のみ。トグルは V5 で disabled + 理由、履歴/アップロード/解除の選択行、種別のセグメント型トグル、強度/忠実度スライダー、+5 Anlas の料金文言。ピッカー/アップロードは `target="reference"` で共用）。生成ボタンはコンポーザ内には無く `PromptExpanderControlBar` にある。生成パラメータの背景透過スイッチの下に強調段数（なし/{}/{{}}/{{{}}}）のセグメント型トグルを置き、V5・透過OFF でも隠さず理由を文言で出す。透過タグはエントリの最終プロンプトに保存されず設定の効きを画面で確かめられないため、正/ネガ両欄の直下に `TransparentTailPreview`（`.prompt-expander__transparent-tail`）で「送信時に追加: …」を出す。タグと重複判定は `constants/promptExpander.ts` の `transparentBackgroundTags` / `appendedTags` / `normalizeTagForMatch`（backend の `merge_tags` のミラー）で組み立てる。漫画モード中はネーム欄の直上に記法チップ（「」『』【】《》①: カーソル位置へ挿入・選択範囲を包む・①は行頭に連番）と凡例、漫画セクションに「ナレーション枠を自動で入れる」トグル（`manga_narration`、既定OFF）。あらすじ欄の「あらすじからネームを下書き」（`draftScript` → `POST /manga-script`）はネーム欄へ記法付きネームを入れ、`scriptUndo` で「元に戻す」を出す。画面全体への画像ドロップ（`useWindowFileDrop`）は `PromptExpanderDropChooserModal`（NovelAI 風「この画像で何をしたいですか？」: i2i元 / インペイントの元 / 精密参照、履歴に残す・メモ付き）で入れ先を選ばせ、`uploadImage` 後に `openPromptExpanderSection` で該当セクションを開いて scrollIntoView。インペイント選択時は `use_inpaint` を ON にしてマスク編集モーダルを続けて開き、精密参照選択時は `use_precise_reference` を ON にする
    PromptExpanderInpaintModal.tsx  マスク編集（react-sketch-canvas。ブラシ/消しゴム/undo/redo/クリア）。マスクのプリセットは通常ゲームと同じ `/api/game/masks` を共用する。書き出しは 104x152 固定にせず元画像の 1/8 で求める
    PromptExpanderExpansionPanel.tsx 欄直下のインライン拡張結果カード（欄へ反映／この内容で生成／破棄）
    PromptExpanderEntryList.tsx / EntryCard.tsx  履歴セクション（絞り込みチップ すべて/通常/漫画/アップロード = localStorage `prompt_expander_entry_filter`、欄へ復元・このプロンプトで再生成・i2i元・通常プレイ/TSFシナリオへ・削除）。画像は右クリック保存が効くよう <button> で包まず div[role=button]。プレビューは ImagePreviewModal に className="prompt-expander-preview" で 96vw/96vh 拡大（閉じる/前後ボタンは枠内に置き直し、`positionLabel` で n / N、表示中カードは `--previewed` で強調）。背景透過エントリは `useTransparentImage`（`PROMPT_EXPANDER_ALPHA_OPTIONS`、Adventure と同じ threshold 12）で表示時に切り抜いてチェッカーボード上に出し、切り抜き中はスピナー、「透過PNGを保存」（切り抜き後の blob URL を `download`）と「参照にする」（`selectEntryAsReference`）を追加。バッジ末尾に「インペイント」「精密参照」「透過」。表示中の blob URL は `useTransparentImage` が `retainTransparentImage` で保持し、`utils/imageAlpha.ts` のキャッシュ（`CACHE_LIMIT` 48）は保持されていない結果だけを退避・revoke する（revoke 済み blob URL は `<img>` には残るが「名前を付けて画像を保存」の再取得で失敗するため）。`onError` の原本フォールバックは保険。プレビューも同じ URL を渡し `prompt-expander-preview--transparent` を付ける
    PromptExpanderSettingsPanel.tsx テキストモデル、「欄へ復元」でシードも復元する（`restore_seed`、既定OFF）、PEメモリ＋「メモリ情報を持ってくる」
    PromptExpanderUploadDialog.tsx  添付（履歴に残す／i2i元にする。`target="reference"` では「精密参照に使う」）
    PromptExpanderSuggestModal.tsx  メモリ＋欄の下書きからの好みキャラ提案（取得結果は閉じても保持し、次回開いてもリセットしない）
    PromptExpanderSourcePickerModal.tsx  i2i元／精密参照ピッカー（`target` で入れ先を切替。PEエントリ／プレイセッション=AdventureSessionPickerModal再利用）
    PromptExpanderEntryGrid.tsx / EntryPickerModal.tsx  他画面から再利用するPE画像ピッカー

  gallery/
    GalleryScreen.tsx         セッション/履歴/お気に入り表示と検索
    GalleryCard.tsx
    ComparisonSliderModal.tsx 画像比較
    PlaySummaryModal.tsx
    SharePreviewCard.tsx

  panel/
    CharacterStatePanel.tsx   通常ゲームの人物状態
    CharacterPanel.tsx        複数人物の要約（登場 ON/OFF・人数）
    CharacterCastModal.tsx    登場人物の設定（一覧＋姿・ネガティブ・性格の編集）
    CharacterDetailEditor.tsx 1 人分の編集（blur/閉じるときに保存）
    CharacterGroupPresetModal.tsx 組み合わせプリセットの保存・入れ替え
    CharacterPresetPicker.tsx
    CastToggle.tsx            ON/OFF のトグルスイッチ

  settings/
    SettingsScreen.tsx
    PlayMemorySettings.tsx    セッションプレイメモ設定
    MemorySettings.tsx        ユーザーメモ生成/編集
    SpeechSynthesisSettings.tsx
    AvatarModelSettings.tsx   3Dモデル(VRM)の登録(ドロップゾーン+隠し file input `multiple`。複数ファイルを順に登録し、進捗 i/n をスピナーに出す。失敗分は飛ばして続ける)、キャラクター別のグループ表示(`groupAvatarModels`。見出しはキャラクター名の toggle ボタン(`aria-expanded`)・差分数・「キャラクター名を変更」(全件 PATCH)。キャラクターは既定で閉じ、開閉は localStorage `avatar_settings_group_open` に保持。未分類は末尾「キャラクター未設定」で常に展開。付け替え・自動分類で入ったグループは開く。`data-testid="avatar-group"`)、ドロップゾーン下のツールバー「ファイル名から自動分類」(`POST /api/avatars/auto-classify`。未設定の項目だけ埋め、結果を `role="status"` に出す)、親へ `onSummaryChange({total, characters})` で件数を知らせる(設定画面の見出し要約用)、各行に差分ラベル(未分類はモデル名)・モデル名(副次)・作者・ライセンス(リンク)・サイズ・登録日、行末に VRM 0.x/1.0 バッジとゴミ箱アイコン、「キャラクターを編集」でインライン編集(キャラクター名は既存名の datalist、差分の説明。未設定の欄は `classifyAvatarFilename(model.name)` で事前入力。空欄で解除。`data-testid="avatar-character-editor"`)、改名、削除確認。設定画面(`SettingsScreen`)では最下部(リセットの手前)の折りたたみセクションに置き、既定は閉じる(localStorage `settings_avatar_section_open`、`data-testid="settings-avatar-toggle"`、見出しに「登録 N件・キャラクター M」の要約)
    AvatarPreviewModal.tsx    登録済み VRM のプレビュー(表情 6 種・身振り 8 種を LLM 無しで確認。口は動かない)
    SelfProfileEditor.tsx
    CharacterChatRealWorldSettings.tsx キャラチャットのセレナの Web 検索・天気のトグル(localStorage)。`GET /api/settings/user` の `web_search_configured` / `weather_configured` が false なら説明文を添える(トグルは常に操作可能)。Web 検索を ON にするときだけ、利用条件(i18n `settings.characterChatWebSearchTerms`。BYOK 前提の 5 行の要約・Tavily Acceptable Use Policy へのリンク・「詳細な注意事項」の折りたたみ(Tavily の規約の遵守・セーフガード・送信される情報・API キーと料金・検索結果・利用の制限の 6 節)・同意の一文)への同意を `ConfirmDialog` で求め、キャンセルなら OFF のまま。「Web検索の利用条件を読む」で同じ本文を閉じるボタンだけのダイアログ(`cancelLabel` 省略)で読み返せる
```

## 主要型

- `InstructionType`: `dress_up | reality_alter | conversation | action | image_only`
- `HistoryItem`: 指示、画像、心境、前後記述、タグ、seed、情景画像
- `SessionCharacter` / `CharacterPreset`: 複数人物と再利用定義
- `PlayMemoryState`: セッションの自動/ユーザーメモ本文とON/OFF
- `ChatMessage` / `PendingMessageIdentity`: 履歴ID確定前後のメッセージ対応
- `AdventureRun` / `AdventureTurn` / `AdventureImagePrompt`: Adventure API契約
- `HistoryLookbackTargets`: 指示タイプごとの履歴遡及対象

## i18n、CSS、テスト

- i18n は `frontend/src/i18n/` に名前空間ごとのファイルで持つ（`ja/<namespace>.ts` と `en/<namespace>.ts`、各言語の `index.ts` が結合、`i18n/index.ts` が初期化と `TranslationKey` 型を公開）。`t()` のキーは ja のリソースから型付けされ、存在しないキーや ja/en の乖離は `tsc` と `src/i18n/index.test.ts` で検出される。`t(\`ns.${x}\`)` のような動的キーは `x` を文字列リテラルの union 型にする（`string` のままでは型エラー）。新規UI文字列は両言語を更新する。
- `SideMenu` の `isActive` は完全一致に加えて `pathname.startsWith("{path}/")` も見る。詳細ページ（`/prompt-expander/:id`、`/adventure/:runId`、`/gallery/:sessionId`）で親項目が非活性になると、その項目から一覧へ戻れることに気付けないため。`/play/new` だけは従来どおり特例で先に判定する。
- 各大規模画面は隣接CSSを持つ。既存レイアウトを保ち、変更画面だけ確認する。
- `hooks/usePersistedSectionState.ts` はモジュールレベルのストア＋`useSyncExternalStore`で、マウント中のセクションIDと既定値をレジストリに持つ。`setAllPromptExpanderSections(open)` と `usePromptExpanderSectionsAllOpen()` はそのレジストリを見るので、セクションを増やしても固定リストの更新は要らない。
- Context単体テストは `frontend/src/contexts/tests/`、E2Eは `frontend/tests/e2e/`。
- 主な対象E2E: `action-mode.spec.ts`、`image-only-preview.spec.ts`、`gameplay-mocked.spec.ts`(通常プレイのエクスポート・会話ストリーム・削除/修正と右パネル各セクションをバックエンド無しで固定)、`adventure-mode.spec.ts`、`adventure-portrait-alpha.spec.ts`、`prompt-expander.spec.ts`。
- 持ち物の型は `apis/adventure.ts` の `AdventureInventory` / `AdventureInventoryItem` / `AdventureInventoryLogEntry` / `AdventureItemAction` / `AdventureTurnOptions`（`submitTurn` の options）。カテゴリ・操作の語彙は backend `consts/adventure_inventory.py` と一致させ、表示名は `adventure.inventoryCategory.*` / `adventure.inventoryAction.*`。
- Adventure 画面の純関数は `utils/adventureFrames.ts`（`buildStageFrames`: run → ステージ用フレーム列、`partnerPortraitInherited` / `partnerPortraitReasonKey` / `frameDaySlot`）、`utils/adventureSetupPrefs.ts`（セットアップ設定の localStorage 読み出しと正規化）、`utils/adventureVoiceSegments.ts`（読み上げセグメント化）、`utils/adventureFormat.ts`（`formatAnlasEstimate` / `mediaUrl` / `speechStyleLabel`）、`utils/adventureSceneView.ts`（`buildAdventureSceneView`: 表示中の本文・行動・現在地・選択肢・持ち物・romance の攻略対象名/服装・トークモードの会話をまとめた `AdventureSceneView`）に分け、定数（プリセット・ターン数境界・語り手の声・口調・localStorage キー）は `constants/adventure.ts` に置く。いずれも vitest 対象。
- Adventure の台本形式ユーティリティは `utils/adventureDialogue.ts`（`parseDialogueSegments` / `partnerLines` / `joinForSpeech` / `stripStageDirections`）。対面会話モードの見積もりは `utils/adventureTurnTimeEstimate.ts` の `companionMode`。
- 定数ミラー: `constants/promptExpander.ts`（画像モデル4種、キャラ上限 V5=22/V4.5=6、サイズ、漫画モードのコマ数/レイアウト/セリフ言語と `supportsMangaMode`、精密参照の種別/既定強度/`PROMPT_EXPANDER_ANLAS_PER_REFERENCE`/`PROMPT_EXPANDER_ANLAS_WARN_SUPPRESSED_KEY`/`supportsPreciseReference`、背景透過の `usesNativeTransparency`/`PROMPT_EXPANDER_ALPHA_OPTIONS`）。`V5_USAGE_WARN_SUPPRESSED_KEY` は `constants/novelaiImageModels.ts` に集約。`constants/companionAvatar.ts` は 3D モデルの表情 6 種・身振り 8 種で、backend `consts/companion_avatar.py` と完全一致させる（LLM に選ばせる語彙＝FE が実装している語彙）。衣装差分のキー("1","2",…)は手番ごとにバックエンドが組み直すため FE に定数は無い。
