export const characterChat = {
  title: "キャラチャット",
  hub: {
    intro:
      "TSFシナリオを経由せず、キャラクターと1対1で話せます。あなたの好みや過去のプレイを踏まえて会話し、姿は過去の画像から選べます。",
    baseSection: "案内役のキャラクター",
    baseIntro:
      "TSF Closet の案内役。あなたの好みや過去のプレイを覚えていて、最近のやり取りや傾向を聞くと調べて答えます。アプリの機能についても話せます。",
    openBase: "セレナと話す",
    createSection: "セッションの人物と話す",
    createIntro:
      "過去のプレイの人物を、その時点の心境・経緯・姿のまま呼び出して会話します。",
    createButton: "セッションから作る",
    generatePortraitToggle: "立ち絵を生成する",
    generatePortraitToggleHint:
      "ONにすると、選んだ画像をそのまま使わず、外見タグから全身の立ち絵を描きます（画像生成の待ち時間がかかります）。OFFなら選んだ画像をそのまま姿にします。",
    pickerTitle: "話す相手の姿と時点を選ぶ",
    threadsSection: "会話の続き",
    threadsEmpty: "まだ会話はありません。",
    filterLabel: "会話の種類で絞り込む",
    filter: {
      all: "すべて",
      base: "案内役",
      session: "セッション",
      adventure: "シナリオ",
      character: "キャラクター",
    },
    filterEmpty: "この種類の会話はまだありません。",
    kindCharacter: "キャラクター",
    characterSection: "作ったキャラクターと話す",
    characterIntro:
      "キャラクター画面で名前・一人称・性格・知識・姿を決めたキャラクターと話します。",
    characterButton: "キャラクターを選ぶ",
    characterManage: "キャラクターを管理する",
    characterPickerTitle: "話すキャラクターを選ぶ",
    characterPickerEmpty:
      "まだキャラクターがありません。キャラクター画面で作れます。",
    characterPickerCreate: "新しいキャラクターを作る",
    characterPickerLoading: "キャラクターを読み込んでいます...",
    characterPickerFailed: "キャラクターを読み込めませんでした。",
    kindBase: "案内役",
    kindAdventure: "シナリオ",
    kindSession: "セッション由来",
    messageCount: "{{count}}件",
    lastMessageEmpty: "（まだ会話がありません）",
    delete: "この会話を削除",
    deleteTitle: "会話を削除しますか？",
    deleteBody: "{{name}}との会話と立ち絵を削除します。元に戻せません。",
    deleteConfirm: "削除する",
    cancel: "キャンセル",
    loading: "読み込み中...",
    creating: "キャラクターを準備しています...",
  },
  room: {
    back: "一覧へ戻る",
    backToScenario: "シナリオへ戻る",
    adventureFollow: "シナリオの姿に合わせる",
    adventureFollowHint:
      "表示モードに合わせた既定（合成モードなら相手が写る最新の場面画像、それ以外は最新の立ち絵）に戻し、以後もシナリオの変化に追従します。",
    adventureUsePartnerPortrait: "攻略対象の立ち絵を使う",
    adventureUseScene: "場面の画像を使う",
    adventureRedrawFromScene: "場面の画像から立ち絵を描く",
    adventureRedrawFromSceneHint:
      "相手が写る最新の場面画像を参照に、外見タグから全身の立ち絵を描きます（画像生成の待ち時間がかかります）。",
    preciseEconomyHint:
      "V5 Full の節約モードでは精密参照は使えません。V4.5 か V5（節約モード以外）のモデルで使えます。",
    adventurePreciseToggle: "精密参照を使う",
    adventurePreciseHint:
      "ONにすると場面画像を精密参照（character reference）として送り、参照1枚あたり Anlas を追加消費します。",
    adventureAnlasBody:
      "精密参照を使って立ち絵を描きます。参照1枚あたり Anlas を追加消費します。続けますか？",
    adventureUnavailable:
      "このシナリオは終了または削除されています。姿はこの会話の中だけで変えられます。",
    adventureNoImage: "画像がありません",
    avatarSection: "キャラクター表示",
    avatarLive2d: "Live2D",
    avatarLive2dHint:
      "セレナ専用の同梱モデル。表情・まばたき・読み上げに連動し、全身／寄り表示を切り替えられます。衣装を選ぶと、表示している間はその衣装が今の姿になります（会話での着替えは立ち絵にだけ残ります）。",
    avatarLive2dCurrent: "表示中: Live2D（{{costume}}）",
    // 同梱 Live2D 衣装の表示名。id はバックエンドの LIVE2D_COSTUMES にある
    live2dCostumes: {
      dress: "ドレス",
      princess: "プリンセス",
      bunny: "バニー",
    },
    avatarLive2dUnavailable:
      "Live2D SDK が配置されていないため選べません。設定画面の「Live2D モデル」に導入手順があります。",
    live2dSdkPathPackaged: "配布版の配置先: backend/static/live2d/vendor/",
    live2dSdkPathDev: "ソースから起動する場合: frontend/public/live2d/vendor/",
    live2dCamera: "Live2D の表示範囲",
    live2dFull: "全身",
    live2dPortrait: "寄り",
    live2dLoading: "Live2D を読み込んでいます…",
    live2dFailed:
      "Live2D を表示できないため、立ち絵に戻しました。「姿」から再選択できます。",
    avatarCurrent: "表示中: {{name}}（{{source}}）",
    avatarCurrentNone: "3Dモデルなし（2D 立ち絵を表示）",
    avatarAuto: "自動（既定）",
    avatarAutoHint:
      "キャラクター画面で 3D モデルを決めたキャラはそのモデル、案内役は同梱の専用モデル、シナリオ由来は対面会話モードのモデル、いずれも無ければキャラクター名が一致する登録済みモデルを使います。",
    avatarNone: "2D 立ち絵を使う",
    avatarRegistered: "登録済みモデルから選ぶ",
    avatarRegisteredLoading: "モデル一覧を読み込んでいます...",
    avatarRegisteredEmpty:
      "登録済みの 3D モデルはありません。設定画面の「3Dモデル (VRM)」から登録できます。",
    avatarRegisteredFailed: "モデル一覧を読み込めませんでした",
    avatarSourceBundled: "同梱モデル",
    avatarSourceRegistered: "登録済みモデル",
    avatarSourceCharacter: "キャラクターの設定",
    avatarSourceRun: "シナリオの設定",
    avatarMissing:
      "選んでいた 3D モデルが削除されていたため、自動に戻しました。",
    appearanceTagsOnly:
      "モデルを表示中なので外見タグだけ更新しました。モデルの見た目は変わりません。立ち絵は「姿」の「立ち絵を描き直す」で描けます。",
    portraitPendingNotice:
      "立ち絵はまだ描いていません。ステージの「新しい姿を描く」を押すと、1 枚描きます。",
    portraitPendingLabel: "新しい姿の立ち絵は、まだ描いていません",
    changeQueuedNotice:
      "立ち絵はまだ変わっていません。ステージの「新しい姿を描く」を押すと、依頼の内容から外見タグを作り、立ち絵を1枚描きます。",
    changeQueuedModelNotice:
      "モデルを表示中なので、見た目は変わりません。「姿」の「立ち絵を描き直す」を押すと、依頼の内容から外見タグを作り、立ち絵を1枚描きます。",
    changeTagsBusy: "着替えの内容を外見タグにしています...",
    pendingChangeTitle: "着替えの依頼（まだ描いていません）",
    pendingChangeHint:
      "「新しい姿を描く」か「立ち絵を描き直す」を押すと、この内容から外見タグを作って描きます。",
    drawPendingPortrait: "新しい姿を描く",
    changeAppearance: "姿を変更",
    appearancePickerTitle: "姿にする画像を選ぶ",
    regeneratePortrait: "立ち絵を描き直す",
    regeneratePortraitHint:
      "いまの外見タグから全身の立ち絵を描き直します（画像生成の待ち時間がかかります）",
    appearanceMenu: "姿",
    lightingHeading: "ライティング",
    lightingHint:
      "3D モデルへの光の当て方です。TSFシナリオと設定のプレビューにも反映されます。",
    lightingUnavailable:
      "3D モデルを表示しているときに使えます（2D 立ち絵と Live2D には効きません）。",
    lightingPresets: {
      standard: "標準",
      bright: "明るめ",
      sunset: "夕暮れ",
      night: "夜",
    },
    expressionMenu: "表情",
    cameraHeading: "カメラ",
    cameraFramings: {
      full: "全身",
      upper: "上半身",
      face: "顔",
    },
    cameraLive2dNote:
      "Live2D の寄り・引きは、画面上の切り替えを使ってください。",
    cameraPortraitNote: "3D モデルを表示しているときに使えます。",
    expressionHeading: "表情",
    expressionReset: "返答の表情に戻す",
    expressionHint:
      "選んだ表情は、次の返答が届くか「返答の表情に戻す」を押すまで続きます。",
    expressionMissingNote:
      "押せない表情は、このモデルに用意されていません。選んだ表情は次の返答が届くまで続きます。",
    expressionLive2dNote:
      "Live2D で試せるのは、ふつう・うれしい・かなしい・おこるの 4 つです。",
    expressionPortraitNote:
      "2D 立ち絵の表情は、下の「表情差分」で描くと試せるようになります。",
    expressionPortraitVariantsNote:
      "表情差分を描いた表情を試せます。描いた表情は、返答の表情に合わせて自動で切り替わります。",
    expressionVariantsHeading: "表情差分（2D 立ち絵）",
    expressionVariantsHint:
      "いまの立ち絵から、表情だけを変えた立ち絵を描きます。✓ は描いた表情です。",
    expressionVariantsNoPortrait:
      "立ち絵が無いため描けません。先に「姿」メニューで立ち絵を描いてください。",
    expressionPreciseHint:
      "ONにするといまの立ち絵を精密参照（character reference）として送り、参照1枚あたり Anlas を追加消費します。",
    expressionVariantsProgress:
      "「{{expression}}」を描いています（{{current}}/{{total}}）",
    expressionVariantsGenerate: "選んだ表情を描く（{{count}} 枚）",
    expressionVariantsCost:
      "表情ごとに 1 枚ずつ画像を生成します（待ち時間がかかります）。立ち絵を描き直したら、表情差分も描き直します。",
    expressionVariantsOnePerClick:
      "表情は 1 つずつ描きます（押すたびに 1 枚）。立ち絵を描き直したら、表情差分も描き直します。",
    expressionAnlasBody:
      "精密参照を使って表情差分を描きます。参照1枚あたり Anlas を追加消費します。続けますか？",
    gestureHeading: "しぐさ",
    gestureUnavailable: "しぐさは 3D モデルを表示しているときに試せます。",
    resetAppearance: "最初の姿に戻す",
    resetAppearanceHint:
      "作成したときの姿（同梱の立ち絵、または選んだ画像とタグ）に戻します。画像生成はしません。",
    resetAppearanceUnavailable: "いまが最初の姿です",
    generatePortrait: "立ち絵を生成",
    portraitMissing:
      "立ち絵の画像がありません。backend/images/character_chat/{{file}} に画像を置くか、「立ち絵を生成」で外見タグから描けます。",
    portraitMissingCharacter:
      "立ち絵がありません。「立ち絵を生成」で外見タグから描けます。",
    portraitBusy: "立ち絵を描いています...",
    portraitBusyHint:
      "画像生成には1分ほどかかることがあります。他の画面へ移動しても生成は続き、戻ると反映されます。",
    appearanceUpdating: "姿を差し替えています...",
    sourceBase: "同梱の立ち絵",
    sourceSession: "セッションの画像",
    sourcePromptExpander: "Prompt Expander の画像",
    sourceCharacter: "キャラクターの立ち絵",
    sourceStanding: "生成した立ち絵",
    appearanceTitle: "いまの姿",
    appearanceTags: "外見タグ",
    summaryTitle: "会話の要約",
    summaryEmpty: "会話が進むと、ここに要約が残ります。",
    summarize: "ここまでの会話を覚えてもらう",
    summarizeHint:
      "まだ要約していない会話を「会話の要約」へまとめます（文章の生成を1回行います）。",
    summaryDone: "ここまでの会話を覚えました",
    summaryDoneHint: "内容は右パネルの「会話の要約」で確かめられます。",
    summaryDoneMore:
      "まだ要約していない会話が残っています。もう一度押すと続きをまとめます。",
    summaryEmptyResult:
      "要約の文章が返ってきませんでした。もう一度お試しください。",
    sound: "サウンド設定",
    voiceEnable: "返答を読み上げる",
    voiceEnableHint: "返答が確定したら AivisSpeech で読み上げます。",
    voiceReplay: "この返答を読み上げ",
    voiceReplayHint: "この返答を読み上げる（再生中なら停止）",
    log: "ログ",
    logTitle: "会話ログ",
    close: "閉じる",
    details: "キャラクターの情報",
    notFound: "この会話は見つかりませんでした。",
  },
  thread: {
    emptyHint: "{{name}}に話しかけてみましょう。",
    you: "あなた",
    phase: {
      plan: "記憶を確認しています...",
      search: "最新の情報を調べています...",
      propose: "おすすめのプレイを考えています...",
      reply: "返事を考えています...",
      portrait: "立ち絵を描き直しています...",
      memory: "会話を整理しています...",
    },
    lookups: "調べたこと: {{kinds}}",
    lookupWithQuery: "{{kind}}「{{query}}」",
    citationQuery: "検索語: {{query}}",
    citationWebQuery: "Web検索に送った語: {{query}}",
    citationRefusedQuery: "送らなかった検索語: {{query}}",
    lookupRefused: "{{kind}}（利用規約により見送り）",
    citationSources: "出典",
    citationOpenSession: "このセッションをギャラリーで開く",
    citationNoText: "この返答の時点では内容を記録していません。",
    lookupKind: {
      recent_sessions: "最近のセッション",
      session_detail: "セッションの詳細",
      search_sessions: "過去の検索",
      tendencies: "傾向・統計",
      recent_adventures: "TSFシナリオ",
      web_search: "Web検索",
      weather: "天気",
      app_updates: "更新履歴",
    },
    appearanceChanged: "姿が変わりました",
    appearanceChangeQueued: "着替えの依頼を受け取りました",
  },
  input: {
    placeholder: "{{name}}に話しかける",
    send: "送信",
    hint: "Enter で送信、Shift+Enter で改行",
  },
  proposal: {
    chip: "おすすめのプレイを聞く",
    chipHint:
      "セレナが、あなたの好みや過去のプレイから、次に遊ぶプレイを1つ提案します。",
    requestMessage: "おすすめのプレイを教えて",
    label: "おすすめのプレイ",
    character: "キャラクター",
    selfMode: "自分自身モード",
    firstInstruction: "最初の指示",
    startNote:
      "開始すると最初の指示が入力欄に入ります。確認してから送信してください。",
    start: "このキャラクターでプレイを始める",
    starting: "プレイを準備しています...",
    startFailed: "プレイを開始できませんでした。",
    legacyCharacter:
      "このキャラクターはキャラクター画面へ移りました。キャラクター画面の「このキャラでプレイ」から始めてください。",
    selfProfileMissing:
      "自分自身モードのキャラ設定が未登録のため始められません。先に設定画面で登録してください。",
  },
  panel: {
    title: "メモリと情報",
    memory: "ユーザーメモリ",
    memoryHint: "会話のたびに最新の内容を読み、話題選びと気遣いに使います。",
    memoryEmpty:
      "ユーザーメモリはまだありません。設定画面のメモリで生成・編集できます。",
    openSettings: "設定画面を開く",
    summary: "会話の要約",
    summaryHint: "一定件数ごとに自動で更新されます。",
    summaryHintManual:
      "会話がたまると、入力欄の上に「ここまでの会話を覚えてもらう」が出ます。押すと更新されます。",
    session: "セッションの概要",
    sessionHint:
      "作成したときのセッションの状態です（以後の進行には追従しません）。",
    sessionSummaryEmpty:
      "このセッションの要約はまだ生成されていません（ギャラリーから生成できます）。",
    updatedAt: "最終プレイ: {{date}}",
    stage: "心理段階",
    stats: "開花 {{bloom}} / 羞恥 {{shame}} / 適応 {{adaptation}}",
    transformations: "変身回数: {{count}}",
    selfMode: "自分自身モードのセッション",
    selfModeDesc:
      "パラメータ追跡は無効です。性格プロフィールとセッションの経緯から応答します。",
    attributes: "付与された属性",
    timeline: "経緯（古い順）",
    outfit: "服装",
    playMemory: "プレイメモ",
    appearance: "姿",
    avatar: "キャラクター表示",
    adventure: "シナリオの状況",
    adventureHint:
      "紐づく TSF シナリオの現在値です。会話のたびに最新を読みます。",
    affection: "好感度 {{value}}（{{stage}}）",
    day: "Day {{day}} {{slot}}",
    dating: "交際中",
    gifts: "贈ったもの",
    milestones: "達成した節目",
    recentScenes: "直近の場面",
    speechStyle: "口調",
    character: "キャラクター設定",
    characterHint:
      "キャラクター本体の設定です。ここで直すと、このキャラクターの他の会話と通常プレイの登場人物にも反映されます。",
    characterOpen: "キャラクター画面で開く",
    characterLoading: "キャラクターを読み込んでいます...",
    characterLoadFailed: "キャラクターを読み込めませんでした。",
    characterMissing:
      "紐づいていたキャラクターは削除されています。会話はいまの名前と一人称のまま続きます。",
    characterSessionIntro:
      "このセッションの人物に、性格・口調・知識などのキャラクター設定を重ねられます。セッションの経緯はそのまま残ります。",
    characterCreateFromThread: "いまの名前と姿でキャラクターを作る",
    characterChoose: "作ったキャラクターを重ねる",
    characterUnlink: "キャラクター設定を外す",
    characterUnlinkHint:
      "外すと、名前と一人称はセッションの人物に戻ります。キャラクター本体は残ります。",
    characterUnavailableBase:
      "案内役のキャラクターには、キャラクター設定を重ねられません。",
    characterUnavailableAdventure:
      "シナリオの人物の設定は、シナリオの側で決まります。",
    characterAppearanceNote:
      "会話中の姿は「姿」メニューで変えられます。キャラクター本体の外見と立ち絵はキャラクター画面で編集します。",
    runMissing:
      "このシナリオは終了または削除されています（最後に読んだ状態です）。",
    timelineType: {
      dress_up: "着替",
      reality_alter: "改変",
      action: "行動",
      conversation: "会話",
      image_only: "画像",
    },
  },
  errors: {
    loadFailed: "会話を読み込めませんでした",
    sendFailed: "送信に失敗しました",
    portraitFailed: "立ち絵を描けませんでした",
    createFailed: "キャラクターを作れませんでした",
    appearanceFailed: "姿を変更できませんでした",
    avatarFailed: "キャラクター表示を切り替えられませんでした",
    deleteFailed: "会話を削除できませんでした",
    linkFailed: "キャラクター設定を変更できませんでした",
    expressionFailed: "表情の立ち絵を描けませんでした",
    summaryFailed: "会話の要約を作れませんでした",
  },
};
