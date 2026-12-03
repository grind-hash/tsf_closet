export const adventure = {
  title: "TSFシナリオ",
  stepSource: "① 開始セッション",
  stepSourceHint: "どのキャラクター・状態から始めるか選んでください",
  stepMission: "② ミッション",
  stepMissionHint: "挑戦する目的の種類を選び、内容を確認してから開始します",
  newRun: "新しいシナリオ",
  savedRuns: "保存されたシナリオ",
  continueLast: "中断したシナリオを再開",
  sourceSession: "開始セッション",
  sourceState: "開始状態",
  currentState: "現在の状態",
  selectedSourceSummary: "選択中: {{name}} ・ {{state}}",
  unnamedCharacter: "名前未設定",
  sourcePicker: {
    change: "変更",
    select: "選択する",
    selectCurrent: "現在の状態で選択",
    openHistory: "{{name}} の時点を選ぶ",
    close: "選択画面を閉じる",
    notSelected: "未選択",
    tabPromptExpander: "Prompt Expander",
    promptExpanderOrigin: "Prompt Expander",
    tabCharacters: "キャラクター",
    characterOrigin: "キャラクター",
    characterNoPortrait:
      "立ち絵が未設定のため選べません。キャラクターメイクで立ち絵を用意してください",
    charactersEmpty: "まだキャラクターがいません",
    charactersLoadFailed: "キャラクターを読み込めませんでした",
    characterCreateLink: "キャラクターメイクで作る",
    characterPersonaHint:
      "このキャラクター本人として遊びます。名前・性格・口調・知識が主人公に反映されます",
    characterPartnerHint:
      "このキャラクターが攻略対象になります。名前・性格・口調はキャラクターの設定を使います",
    sessionMeta: "{{items}}枚・{{date}}開始",
    currentHeading: "選択中",
    openSelectedHistory: "時点の一覧を見る",
  },
  startMode: "開始方式",
  startModes: {
    generated: "自動生成",
    authored: "シナリオを選ぶ",
  },
  startModeHints: {
    generated: "舞台・ゴール・制約をAIが自動で考えます",
    authored: "用意されたシナリオやプレイ済みシナリオから選びます",
  },
  authoredScenarios: "作品シナリオ",
  selectedScenario: "選択中のシナリオ",
  noScenarioSelected: "シナリオが選択されていません",
  selectScenario: "シナリオを選ぶ",
  chooseScenarioAgain: "シナリオを選び直す",
  closeScenarioPicker: "シナリオ選択を閉じる",
  scenarioTabs: {
    authored: "作品シナリオ",
    played: "プレイしたシナリオ",
  },
  noPlayedScenarios: "プレイしたシナリオはまだありません",
  noTemplates: "利用できるシナリオがありません",
  playedScenarioMeta: "{{turns}} / {{maxTurns}}手プレイ",
  templateMeta: "{{turns}}手・{{preset}}",
  matureScenario: "成人向け",
  preset: "ミッション",
  presets: {
    infiltration: "潜入",
    escape: "脱出・帰還",
    negotiation: "交渉",
    disguise: "なりすまし・着替え",
    romance: "恋愛シミュレーション",
  },
  presetHints: {
    infiltration: "見つからずに目的地へ入り込む",
    escape: "閉じ込められた場所から抜け出す",
    negotiation: "相手を説得して協力を得る",
    disguise: "別人として振る舞い、正体を隠し通す",
    romance: "期限の日までに好感度を育てて交際を始める",
  },
  presetExamples: {
    infiltration: "例: 警備の目を盗んで奥の部屋へ",
    escape: "例: 鍵のかかった部屋から脱出する",
    negotiation: "例: 相手の信頼を得て情報を引き出す",
    disguise: "例: 別人に成りすまして潜入を続ける",
    romance: "例: 会話とプレゼントで距離を縮めて告白する",
  },
  romance: {
    days: "日数",
    daysUnit: "日",
    daysHint:
      "{{min}}〜{{max}}日。1日は昼と夜の2回行動できます。開始素材で選んだ人物が攻略対象になり、主人公は下で選んだ自分のキャラクターです",
    player: "主人公（自分）",
    playerHint:
      "恋愛シミュレーションで操作する自分のキャラクター。選択は次回にも保存されます",
    playerLoading: "読み込み中...",
    playerFromSession: "セッションの姿を使う",
    playerFromCharacter: "作ったキャラクターを使う",
    playerSession: "主人公にするセッション",
    playerCharacter: "主人公にするキャラクター",
    playerCharacterHint:
      "このキャラクター本人として遊びます。名前・性格・口調・知識が主人公に反映されます",
    playerState: "主人公の姿（時点）",
    playerName: "呼び名",
    playerNameHint:
      "攻略対象がセリフで主人公を呼ぶ名前。選んだキャラクターの名前が入るので、必要なら書き換えてください。空欄なら選んだキャラクターの名前になります",
    playerNamePlaceholder: "例: ユウヤ",
    partnerPortraitAlt: "攻略対象の立ち絵",
    partnerLabel: "攻略対象",
    partnerSpeechStyle: "攻略対象の口調",
    partnerSpeechStylePlaceholder:
      "例: ため口。語尾を伸ばすギャル口調。一人称はアタシ",
    partnerSpeechStyleHint:
      "空欄なら人物像に合わせて自動で決まります。開始後も変更できます",
    partnerSpeechStyleCharacterHint:
      "空欄ならキャラクターの「口調・話し方」を使います。開始後も変更できます",
    partnerSpeechStyleAuto: "自動（人物像に合わせる）",
    previewTurn: "Day {{day}}/{{total}} {{slot}}（{{turn}}/{{max}}手）",
    day: "Day",
    dayCounter: "Day {{day}}/{{total}}",
    dayCounterHint:
      "いま表示している場面の日付と時間帯です。1日は昼・夜の2枠で、次の行動は Day {{day}}/{{total}} {{slot}} になります",
    dayOpen: "{{day}}日目",
    dayCounterEpilogueHint:
      "エピローグ中です。期限はなく、日々は自由に続きます",
    previewTurnEpilogue: "{{day}}日目 {{slot}}（{{turn}}手目）",
    slot: {
      day: "昼",
      night: "夜",
    },
    affection: "好感度",
    stages: {
      stranger: "知り合い",
      friend: "友人",
      aware: "意識し合う",
      mutual: "両想い",
    },
    money: "所持金",
    moneyUnit: "円",
    hints: "ヒント",
    grantedAttributes: "付与した属性",
    grantedAttributesHint:
      "属性付与で書き換えた相手や世界の設定です。以降のターンでは確定した事実として扱われます",
    workButton: "バイトする",
    workHint: "{{job}}で働いて{{wage}}円を稼ぎます。まれに相手が現れることも",
    workAction: "{{job}}のバイトに出る",
    giftButton: "プレゼントを贈る",
    giftHint: "ショップで購入して、その場で相手に贈ります",
    giftAction: "{{name}}を購入して贈る",
    confessButton: "想いを告げる",
    confessHint: "想いが十分に通じ合った今なら、告白できます",
    confessAction: "{{name}}に想いを告げる",
    attributeButton: "属性を付与",
    attributeHint: "相手の外見・性格・状況・心を書き換えます（現実改変）",
    giftShop: {
      title: "ギフトショップ",
      hint: "購入したプレゼントはそのまま相手に贈ります（1回の行動を消費）。会話のヒントから相手の好みを推理しましょう",
      price: "{{price}}円",
      tiers: {
        budget: "手頃",
        standard: "定番",
        luxury: "高級",
      },
      give: "贈る",
      givenBefore: "贈呈済み",
      insufficientFunds: "所持金が足りません",
      close: "閉じる",
    },
    /**
     * romance だけ呼称が「属性」になる項目の上書き。
     * ボタン等の共通文言は adventure.realityRuleManager.* を使う
     */
    attribute: {
      title: "属性を管理",
      hint: "相手の外見・性格・状況・心を書き換えます。書いた内容はこの世界の確定した事実になります（例: 彼女は猫耳が生えている／彼女は語尾に「にゃ」を付ける／彼女は私に夢中になる）",
      label: "付与する属性",
      placeholder: "例: 彼女は猫耳が生えている",
      manage: "属性を管理",
    },
  },
  presetFromScenario: "このシナリオのミッション",
  missionFlow: {
    step1: "ミッションを選ぶ",
    step2: "自動生成ボタンで舞台・ゴール・制約を作成",
    step3: "内容を確認・編集して開始",
  },
  detailsToggle: "舞台・ゴール・制約を直接入力する",
  detailsDraftHint:
    "入力済みの舞台・ゴール・制約は自動生成の土台として使われます。内容は保たれ、表現が整えられたり空欄が補われたりします",
  maxTurns: "ターン数",
  maxTurnsUnit: "手",
  maxTurnsHint:
    "{{min}}〜{{max}}手。多いほど手掛かりの探索や周辺の調査に余裕が生まれます。そのぶん場面画像の生成回数とプレイ時間は増えます。自動生成するゴールもこの手数に合わせた規模になります",
  generateSetup: "ミッション案を自動生成",
  generatingSetup: "ミッション案を生成中...",
  scenarioDeadline: "{{days}}日間",
  setting: "舞台",
  settingPlaceholder: "自動生成するか、舞台を入力",
  goal: "ゴール",
  goalPlaceholder: "達成条件が明確なゴールを自動生成または入力",
  constraints: "制約",
  constraintsPlaceholder: "制約を1行ずつ入力（最大{{max}}件）",
  constraintsCount: "制約 {{count}}/{{max}}件",
  disabledReason: {
    noSession: "開始セッションを選択してください",
    noObjective: "ゴールを入力するか、自動生成してください",
    tooManyConstraints: "制約は最大{{max}}件です（現在{{count}}件）",
    noScenario: "シナリオを選択してください",
    noPlayerCharacter: "主人公にするキャラクターを選択してください",
    samePartnerAndPlayer: "攻略対象と主人公に同じキャラクターは選べません",
  },
  start: "シナリオを開始",
  storyOptions: "物語の演出",
  narrationVoice: "語りの人称",
  narrationVoiceHint:
    "物語文の主語をどう書くかを選びます。開始後は変更できません。",
  narrationVoices: {
    second_person: "二人称",
    third_person: "三人称",
    first_person: "一人称",
  },
  narrationVoiceExamples: {
    second_person: "例: あなたは二人に声をかけた",
    third_person: "例: 黒髪ボブの彼女は二人に声をかけた",
    first_person: "例: {{pronoun}}は二人に声をかけた",
  },
  narrationPronoun: "一人称",
  speechStyle: "主人公の口調",
  speechStyleChip: "口調",
  speechStyleHint:
    "主人公のセリフの話し方を決めます。開始後も変更でき、次の手番から反映されます。",
  speechStylePersonaHint:
    "主人公にキャラクターを選んでいて口調が「丁寧語」のままなら、キャラクターの「口調・話し方」を使います。",
  speechStyles: {
    polite: "丁寧語",
    casual: "ため口",
    formal: "かしこまった敬語",
    custom: "自由入力",
  },
  speechStyleExamples: {
    polite: "例: 「お待たせしました」",
    casual: "例: 「待たせちゃったね」",
    formal: "例: 「大変お待たせいたしました」",
    custom: "例: 口調を自分で書く",
  },
  speechStyleCustom: "口調の指定",
  speechStyleCustomPlaceholder: "例: 武士のような古風な口調で話す",
  speechStyleManager: {
    title: "口調を変更",
    manage: "口調を変更",
    hint: "主人公と攻略対象のセリフの話し方を変更します。手番は消費せず、次の手番から反映されます。",
    save: "保存",
    close: "閉じる",
  },
  imageGenOptions: "生成オプション",
  imageSettings: "画像生成設定",
  imageModel: "画像生成モデル",
  imageModelDefault: "設定に従う（既定）",
  imageModelHint:
    "このシナリオ専用のNovelAIモデルを選べます。既定では設定画面のモデル（NSFW設定に応じてFull/Curatedが切り替わる）を使います。Curated系は非NSFW向けです。",
  imageModelPlayHint:
    "次回の画像生成から反映されます。Curated系は非NSFW向けです。V5 Full の節約モードでは精密参照が使えません。",
  imageModelOtherProviderHint:
    "この設定はNovelAI画像プロバイダー専用です。現在のプロバイダー(OpenRouter/セルフホスト)では選択しても効果はありません。",
  preciseReference: "精密参照画像を使う",
  preciseReferenceHint:
    "OFFが既定です。ONにすると開始画像をNovelAI精密参照に使い、参照1枚あたり5 Anlasを追加消費します。顔の固定が強まります。",
  preciseReferencePlayHint:
    "次回の画像生成から反映されます。ONにすると参照1枚あたり5 Anlasを追加消費します。",
  preciseReferenceOtherProviderHint:
    "この設定はNovelAI画像プロバイダー専用です。現在のプロバイダー(OpenRouter/セルフホスト)では参照画像を追加費用なしで常に使うため、ON/OFFを切り替えても効果はなく、Anlasも消費しません。",
  preciseReferenceEconomyHint:
    "V5 Full の節約モードでは精密参照は使えません。V4.5 か V5（節約モード以外）のモデルで使えます。",
  v5UsageExhaustedBody:
    "NAI Diffusion V5 の利用上限を使い切っています。このまま生成するとAnlasを消費します。続行しますか？",
  enableCompositeScene: "背景と人物を同時に描く",
  enableCompositeSceneHint:
    "OFFが既定です。既定では背景は開始時に1回だけ生成し、行動に応じて中央の立ち絵のみ更新します。ONにすると、立ち絵の更新後に背景を含む合成シーンも直列で再生成するため、1ターンあたりの画像生成が1回増えて待ち時間が長くなります。",
  enableCompositeScenePlayHint:
    "次回のターンから反映されます。ONの間は毎ターン、立ち絵に加えて合成シーンも直列生成されるため待ち時間が長くなります。",
  enableCompositeSceneCompanionHint:
    "対面会話モード中は合成シーンを描かないため、この設定は効きません。モードをOFFにすると再び有効になります。",
  companionMode: "対面会話モード",
  companionModeHint:
    "OFFが既定です。ONにすると攻略対象が目の前に立ち、1ターン＝1往復の会話になります（あなたの一言に、相手の反応・セリフ・相手からの返し（質問や行動）を2〜5文で返します。拒絶や沈黙など短い返事が意味を持つ場面は短いままです）。昼・夜の区切りは無く、決めた回数の往復で進みます。画像は背景（場所が変わったときだけ）と攻略対象の立ち絵だけを生成し、返ってきたセリフはそのまま読み上げに使えます。セルフホスト(ComfyUI)では背景を生成できません。",
  companionModePlayHint:
    "次のターンから反映されます。ONの間は1ターン＝1往復の会話になり、攻略対象の立ち絵だけを描き、背景は場所が変わったときだけ描き直します（昼夜の区切りはありません）。",
  companionTurns: "ターン数",
  companionTurnsUnit: "ターン",
  companionTurnsHint:
    "対面会話モードでは1ターン＝1往復の会話です。回数を使い切るとシナリオの結果が確定します。手番を使わない雑談は「トーク」でできます。",
  avatar: {
    selectLabel: "攻略対象の3Dモデル",
    none: "なし（立ち絵を表示）",
    setupHint:
      "対面会話モードで、攻略対象の立ち絵の代わりに登録済みの3Dモデル（VRM）を表示します。読み上げに合わせて口が動き、返答ごとに表情と身振りが変わります。3Dモデル表示中は攻略対象の立ち絵を毎ターン描きません。",
    companionOffHint:
      "対面会話モードがONのときだけ使われます（OFFの間は選んでも立ち絵のままです）。",
    playHint:
      "次のターンから反映されます。3Dモデル表示中は攻略対象の立ち絵を毎ターン描きません。",
    noModelsHint: "登録済みの3Dモデルがありません。",
    registerLink: "設定画面の「3Dモデル」で登録する",
    loading: "3Dモデルを読み込み中…",
    loadFailedTitle: "3Dモデルを表示できません",
    loadFailed:
      "3Dモデルの読み込みに失敗したため、立ち絵で表示します。設定画面で登録し直すか、別のモデルを選んでください。",
    deletedModel: "（削除済みのモデル）",
    wardrobeHint:
      "「{{character}}」には衣装差分が{{total}}種あります。着替えの場面では、本文に合わせてモデルが切り替わります（設定画面の「3Dモデル」で分類を変えられます）。",
  },
  companion: {
    turnLabel: "ターン",
    turnCounterHint: "{{turn}} / {{max}} ターン（1ターン＝1往復の会話）",
    turnsLeft: "残り{{count}}",
  },
  partnerPortrait: {
    note: "立ち絵は前の手番のまま（{{reason}}）",
    reason: {
      scene_unchanged: "場面に変化がなかったため",
      partner_absent: "この場面に相手が登場していないため",
      not_requested: "この手番は立ち絵を描かない設定だったため",
      failed: "立ち絵の生成に失敗したため",
      visual_failed: "場面の読み取りに失敗したため",
      pending: "まだ描いていないため",
      unknown: "理由は記録されていません",
    },
  },
  drawOnClickNotice: {
    title: "絵の描き方が変わりました",
    reason:
      "NovelAI の API 利用方針では、生成のたびに人が操作して始めることが求められています。これに合わせて、NovelAI を使っているときは、手番やシナリオ開始のときに絵を自動で描かなくなりました。",
    howTo:
      "メッセージ窓の右上に出る「絵を描く」を押すと、背景・主人公の立ち絵・攻略対象の立ち絵・場面の順に、1回につき1枚ずつ描きます。描かずに次の手番へ進むこともできます。",
    textToo:
      "文章も NovelAI だけで作る設定では、手番ごとの文章生成も1回にしています。「絵を描く」の最初の1回は、物語の場面を読み取ってから1枚描きます。恋愛シミュレーションは、攻略対象の設定ができたあと「物語を始める」を押して始めます。",
    previous:
      "設定画面の「NovelAI でも以前の動きを使う」で以前の動きに戻せますが、この動きは方針に沿わないものを含むため、NovelAI のアカウントが利用停止などの対象になるおそれがあります。",
    confirm: "わかりました",
  },
  drawPending: {
    button: "絵を描く：{{step}}（残り{{count}}枚）",
    buttonUnread: "場面を読み取って絵を描く",
    hint: "NovelAI の利用方針に合わせて、絵は1回押すごとに1枚ずつ描きます。描かずに次の手番へ進むこともできます。",
    hintUnread:
      "最初の1回は、物語の場面を読み取ってから1枚描きます。何枚描くかはそのとき決まり、残りは1回押すごとに1枚ずつ描きます。描かずに次の手番へ進むこともできます。",
    nothingToDraw:
      "場面を読み取りました。この場面で描き直す絵はありませんでした。",
    steps: {
      background: "背景",
      portrait: "主人公の立ち絵",
      partner: "攻略対象の立ち絵",
      composite: "場面",
    },
  },
  openingPending: {
    title: "物語の準備ができました",
    lead: "{{name}}との物語の準備ができました。「物語を始める」を押すと、最初の場面を書きます。",
    hint: "NovelAI の API 利用方針に合わせて、攻略対象の設定と最初の場面を、1回の操作につき1つずつ作っています。",
    start: "物語を始める",
    job: "あなたのバイト先",
    jobValue: "{{job}}（1回 {{wage}}円）",
    period: "期間",
    periodValue: "{{days}}日間",
  },
  regeneratePartnerPortrait: "攻略対象の立ち絵を再生成",
  drawPortraitEveryTurn: "主人公の立ち絵を毎ターン描く",
  drawPortraitEveryTurnHint:
    "ONが既定です。OFFにすると行動しても主人公の立ち絵を更新せず、直前の立ち絵のまま物語が進みます。合成シーンを描く設定のときは、直前の立ち絵をそのまま参照に使います。この設定はブラウザごとに保存されます。",
  drawPortraitEveryTurnCompanionHint:
    "対面会話モード中は主人公の立ち絵を描かないため、この設定は効きません。モードをOFFにすると再び有効になります。",
  drawPartnerEveryTurn: "攻略対象の立ち絵を毎ターン描く",
  drawPartnerEveryTurnHint:
    "ONが既定です。OFFにすると攻略対象の立ち絵を更新せず、直前の立ち絵のまま進行します。合成シーンを描く設定のときは、この立ち絵が合成の参照にも使われます。この設定はブラウザごとに保存されます。",
  turnTimeEstimate: "1ターンの生成時間: 約{{seconds}}秒",
  turnImagesDisabledNotice:
    "※現在の設定では、テキスト生成のみで背景やキャラクターの画像は変更されません。",
  turnImagesDisabledNoticeRomance:
    "※現在の設定では、テキスト生成のみで背景やキャラクターの画像は変更されません（現在地や時間帯が変わったときの背景更新を除く）。",
  portraitAlt: "主人公のポートレート",
  portraitFailed: "立ち絵の生成に失敗しました",
  portraitRetry: "立ち絵を再生成",
  preparing: "シナリオを準備中...",
  preparingTitle: "シナリオを準備しています",
  preparingDetail: "開始場面の物語と画像を生成中です。",
  preparingDetailDrawLater:
    "開始場面の物語を生成中です。絵は始まってから「絵を描く」で1枚ずつ描けます。",
  preparingDetailPartnerOnly:
    "攻略対象の設定を作っています。物語は、次の画面で「物語を始める」を押すと始まります。",
  preparingNote:
    "生成には2分以上かかる場合があります。このまま画面を開いてお待ちください。",
  noRuns: "保存されたシナリオはありません",
  noRunsForFilter: "この条件に一致するシナリオはありません",
  savedRunsCount: "{{count}}件",
  runFilterLabel: "シナリオの絞り込み",
  runFilterAll: "すべて",
  resume: "再開",
  delete: "削除",
  deleteConfirm: "このシナリオを削除しますか？",
  copySetup: {
    button: "設定を写して新しく作る",
    loading: "読み込み中…",
    copied:
      "遊んだシナリオ「{{title}}」の設定を写しました。舞台・ゴール・制約も含め、始める前に書き換えられます。",
    failed: "シナリオの設定を読み込めませんでした。",
    missingSource:
      "開始セッションが見つからなかったため、今の選択のままです。選び直してください。",
    missingPlayer:
      "主人公が見つからなかったため、今の選択のままです。選び直してください。",
    companionWasOn:
      "元のシナリオは対面会話モード（{{turns}}ターン）でした。同じ長さで遊ぶときは、対面会話モードをONにしてください。",
    companionWasOff:
      "元のシナリオは対面会話モードではありません（{{days}}日）。同じ形で遊ぶときは、対面会話モードをOFFにしてください。",
    close: "案内を閉じる",
  },
  loading: "シナリオを読み込み中...",
  back: "シナリオ一覧へ戻る",
  remaining: "残り手番",
  openingScene: "開始場面",
  /** ログ専用の複合ラベル。単独の手番表記には turnNumber を使う */
  turn: "手番 {{number}}・選んだ行動",
  turnNumber: "手番 {{number}}",
  clues: "手掛かり",
  realityRules: "現実改変",
  realityRulesHint:
    "宣言済みの世界ルールです。以降のすべての判定に適用され、ルールが覆う行動だけでミッション失敗にはなりません。",
  /** HUD チップとポップオーバーの見出し */
  realityCosts: "改変の代償",
  realityCost: {
    enable: "改変の代償を有効化する",
    hint: "OFFが既定です。ONにすると、現実改変を確定させるたびに、その改変から生じる予期せぬ代償が1つ生まれます（例: 豪邸の主になる → 固定資産税の通知が届く）。代償は自分の行動で解決するまで物語に残り、現実改変では消せません。未解決の代償を残したまま目標を達成すると、部分的な成功になります。恋愛シミュレーションでは代償が請求として届き、所持金から支払うと解決します。",
    playHint:
      "次の手番から反映されます。ONの間は現実改変のたびに代償が生まれ、未解決の代償を残した成功は部分的な成功になります。OFFにしても記録は残りますが、新しい代償は生まれず、結末にも影響しません。",
    panelHint:
      "現実改変から生じた代償です。自分の行動で解決するまで物語に残り、現実改変では消せません。未解決のまま目標を達成すると部分的な成功になります。",
    panelHintRomance:
      "現実改変から生じた請求です。所持金から支払うと解決します（手番は使いません）。未払いのまま交際が始まると部分的な成功になります。",
    disabledNote:
      "いまは改変の代償がOFFです。新しい代償は生まれず、結末にも影響しません。",
    empty: "まだ代償はありません",
    major: "深刻",
    origin: "手番 {{turn}} の現実改変「{{rule}}」から",
    originNoRule: "手番 {{turn}} の現実改変から",
    resolvedStory: "解決済み（手番 {{turn}}）",
    resolvedPaid: "{{amount}}円を支払い済み",
    pay: "{{amount}}円を支払う",
    paying: "支払い中…",
    cannotPayFunds: "所持金が{{shortage}}円足りません",
    cannotPayEnded: "終了したシナリオでは支払えません",
    cannotPayPast: "過去の場面を表示中は支払えません",
    cannotPayDisabled: "改変の代償がOFFの間は支払えません",
    noteCreated: "代償: {{text}}",
    noteCreatedBill: "代償: {{text}}（請求 {{amount}}円）",
    noteResolved: "代償を解決: {{text}}",
  },
  inventory: "持ち物",
  inventoryEnable: "持ち物システムを有効化する",
  inventoryHint:
    "※シナリオの進行方法に大きな影響があります。OFFが既定です。ONにすると所持品が記録され、受け取り・贈与・使用・着脱・破棄が物語の結果として反映されます。あなたの発言は主張であって事実ではなく、相手の意思や社会的な常識が結果を決めます（現実改変なら直接書き換えられます）。開始時の所持品はありません。",
  inventoryPlayHint:
    "次の手番から反映されます。ONの間はHUDに「持ち物」が現れ、会話や出来事で得た品を相手に渡す・使う・着る・捨てるができます。あなたの発言だけでは持ち物は増えません。※シナリオの進行方法に大きな影響があります。",
  inventoryPanelHint:
    "会話や出来事で実際に手に入れた品だけが並びます。渡す・使うは相手の意思と状況で結果が決まります。",
  inventoryEmpty: "まだ何も持っていません",
  inventoryWorn: "着用中",
  inventoryQuantity: "×{{n}}",
  inventoryObtained: "{{from}}・手番{{turn}}",
  inventoryLog: "最近のやり取り",
  inventoryRecentChanges: "この手番の変化",
  inventoryChanges: "持ち物の変化",
  boundaryChanges: "不快にさせた相手",
  inventoryGiveTarget: "渡す相手",
  inventoryNoTarget: "近くに渡せる相手がいません",
  inventoryActor: {
    self: "自分",
    world: "その場で入手",
    reality: "現実改変",
  },
  inventoryCategory: {
    clothing: "衣類",
    underwear: "下着",
    accessory: "アクセサリー",
    consumable: "消耗品",
    tool: "道具",
    document: "書類",
    key: "鍵",
    gift: "贈り物",
    other: "その他",
  },
  inventoryAction: {
    give: "渡す",
    use: "使う",
    wear: "着る",
    unwear: "脱ぐ",
    discard: "捨てる",
  },
  /** item_action の手番として送る本文。サーバは item_action の構造化データで判定する */
  inventoryActionText: {
    give: "{{name}}を{{target}}に渡す",
    giveNoTarget: "{{name}}を渡す",
    use: "{{name}}を使う",
    wear: "{{name}}を身につける",
    unwear: "{{name}}を脱ぐ",
    discard: "{{name}}を捨てる",
  },
  inventoryLogEntry: {
    item_transfer_in: "{{item}}を{{from}}から受け取った",
    item_transfer_found: "{{item}}を手に入れた",
    item_transfer_out: "{{item}}を{{to}}に渡した",
    item_use: "{{item}}を使った",
    item_discard: "{{item}}を手放した",
    item_wear: "{{item}}を身につけた",
    item_unwear: "{{item}}を脱いだ",
    item_update: "{{item}}が書き換わった",
    boundary_violation: "{{npc}}に不快な思いをさせた",
    reality: "現実改変: {{text}}",
    more: "他{{count}}件",
  },
  /**
   * 現実改変ルールの管理モーダル。romance では「属性」と呼ぶため、
   * 呼称が変わる項目だけ adventure.romance.attribute.* で上書きする。
   * ボタン名に「現実改変」を含めないこと(HUDチップと名前が衝突する)
   */
  promptPreview: {
    open: "プロンプトを確認",
    title: "送信されるプロンプト",
    hint: "1手番で物語・判定・ビジュアルの3回LLMを呼びます。付与した属性や状態は各回の「ユーザー」に載ります。LLMは呼ばれず、手番も消費しません",
    inputLabel: "仮の行動（この入力で送ったと仮定します）",
    inputPlaceholder: "例: 彼女に話しかける",
    reload: "この入力で取り直す",
    loading: "取得中…",
    stages: "呼び出し",
    stage: {
      narrative: "物語",
      resolution: "判定",
      visual: "ビジュアル",
      image: "画像生成",
    },
    systemPrompt: "システム",
    userPrompt: "ユーザー（実際の送信文字列。JSONは読みやすく整形しています）",
    narrativePlaceholder:
      "ビジュアル呼び出しの本文は、物語生成の結果が入る箇所です。事前には確定しないため占位文字列を表示しています",
    scenePrompt: "シーン（合成画像）",
    playerPrompt: "主人公（キャラクター枠）",
    portraitPrompt: "立ち絵",
    npcPrompts: "NPC（キャラクター枠）",
    negativePrompt: "ネガティブ",
    imageNote:
      "いまの場面タグで生成した場合の最終文字列です。NSFW={{nsfw}} / 精密参照={{precise}}",
    close: "閉じる",
  },
  realityRuleManager: {
    title: "現実改変ルールを管理",
    hint: "宣言済みのルールを追加・編集・削除します。ルールは以降のすべての判定に、この世界の確定した事実として適用されます",
    label: "ルールの内容",
    placeholder: "例: 僕の行動は誰にも疑問に思われない",
    manage: "ルールを管理",
    listLabel: "付与済み（{{count}}/{{max}}）",
    listEmpty: "まだ何も付与されていません",
    editAria: "「{{text}}」を編集",
    deleteAria: "「{{text}}」を削除",
    editLabel: "内容を編集",
    saveEdit: "保存",
    cancelEdit: "編集をやめる",
    grant: "付与のみ",
    grantHint: "手番を消費せずに付与します。次のターンから効きます",
    grantAndAct: "付与して行動",
    grantAndActHint: "1手番を消費し、付与した内容を物語として描かせます",
    close: "閉じる",
    duplicate: "同じ内容がすでに付与されています",
    limitReached:
      "付与できるのは{{max}}件までです。不要なものを削除してください",
    removeNote:
      "削除しても、すでに確定した外見や状況は元には戻りません。以降の判定に効かなくなるだけです",
  },
  milestones: "進行目標",
  milestoneDone: "達成済み",
  protagonist: "主人公",
  protagonistToggleHint: "主人公の状態パネルを表示／非表示",
  protagonistHide: "主人公パネルを閉じる",
  protagonistAppearance: "外見",
  protagonistClothing: "服装",
  protagonistUnknown: "まだ情報がありません",
  partnerSection: "攻略対象",
  cast: "登場人物",
  result: {
    turns: "到達手番",
    readLog: "ログを読む",
    replay: "同じシナリオをもう一度",
    backToHub: "シナリオ一覧へ戻る",
    close: "リザルトを閉じる",
    continueEpilogue: "このまま続ける",
  },
  epilogueLabel: "エピローグ",
  epilogueTurns: "{{turn}}手目",
  epilogueTurnsHint:
    "エンディング後の継続プレイ中です。ターン数の期限はありません",
  currentLocation: "現在地",
  yourAction: "あなたの行動",
  log: {
    open: "ログ",
    openHint: "これまでの物語を読む（L）",
    title: "これまでの物語",
    close: "ログを閉じる",
  },
  sound: {
    settings: "サウンド設定",
  },
  voice: {
    title: "セリフ読み上げ",
    enable: "攻略対象のセリフを読み上げる",
    enableHint:
      "手番の完了時に、攻略対象のセリフを AivisSpeech で自動再生します（本文の「名前「セリフ」」行だけを読みます）。再生中はBGMを小さくします。",
    disabledHint:
      "設定 > 音声合成 で読み上げを有効にし、話者を選ぶと使えます。",
    volume: "音量",
    speed: "再生速度",
    stop: "停止",
    replay: "セリフを読み上げ",
    replayHint: "表示中の攻略対象のセリフを読み上げる（再生中なら停止）",
    status: {
      idle: "待機中",
      loading: "音声を合成中...",
      playing: "再生中",
      error: "読み上げに失敗しました",
    },
  },
  bgm: {
    settings: "BGM設定",
    enable: "BGMを再生",
    enableHint: "場面に合わせたBGMを流す（M でミュート切替）",
    volume: "音量",
    autoplayBlockedHint:
      "ブラウザにより自動再生がブロックされています。画面のどこかをクリックすると再生が始まります。",
    chipHint: "現在のBGMと選曲理由を表示",
    panelTitle: "BGM",
    reasonLabel: "選曲理由",
    noReason: "この場面には選曲理由が記録されていません。",
  },
  actionPanel: {
    title: "行動",
    openChat: "トーク",
    openChatHint:
      "{{name}}とキャラチャットで雑談します（手番・好感度・所持金・日数は変わらず、会話の内容は次の手番の物語に引き継がれます）",
    openChatFailed: "キャラチャットを開けませんでした",
  },
  talk: {
    you: "あなた",
  },
  mic: {
    start: "マイクで話す",
    startHint:
      "ブラウザ標準の音声認識で、話した言葉を文字にして入力欄に入れます。文字への変換はブラウザの提供元（Chrome では Google）が行い、このアプリが音声を録音・保存することはありません。",
    listening: "聞き取り中... もう一度押すと止まります",
    autoSend: "認識したらすぐ送る",
    autoSendHint:
      "話し終わると認識結果をそのまま送信します。OFF のときは内容を確認してから送れます。",
    error: {
      "not-allowed":
        "マイクの使用が許可されていません。ブラウザの設定を確認してください。",
      "no-speech": "聞き取れませんでした。もう一度お試しください。",
      network: "音声認識サービスに接続できませんでした。",
      unknown: "音声認識を開始できませんでした。",
    },
  },
  freeInput: "行動や会話を自由に入力",
  freeInputHint:
    "行動や会話をそのまま入力できます。「現実改変：〜」で始めると、以降のすべての判定に適用される世界ルールとして登録されます。Enter で送信、Shift+Enter で改行します。",
  send: "送信",
  regenerateImage: "現在の場面画像を再生成",
  regenerateChoices: "選択肢を再生成",
  regeneratingChoices: "選択肢を生成中...",
  emptyChoices:
    "選択肢がありません。再生成するか、下の入力欄から自由に行動してください。",
  viewingPastControlsHint:
    "過去の場面を表示しています。行動するには最新の場面へ戻ってください。",
  viewFullScreen: "場面画像を拡大表示",
  preview: {
    viewSwitch: "表示する画像を切り替え",
    viewScene: "シーン",
    viewBackground: "背景",
    viewPortrait: "主人公",
    viewOverview: "概要",
    sceneAlt: "場面の詳細",
    backgroundAlt: "背景画像",
    turnLabel: "手番",
    actionLabel: "選んだ行動",
    narrativeLabel: "物語",
    inputKind: {
      choice: "選択肢",
      free_text: "自由入力",
      reality_alter: "現実改変",
      gift: "プレゼント",
      work: "バイト",
      confess: "告白",
      item_action: "持ち物",
    },
  },
  imagePrompt: {
    title: "場面画像のプロンプトを編集して再生成",
    hint: "直前の生成に使われたプロンプトです。不要な表現を削って再生成できます。",
    sceneTags: "場面（背景・構図・照明）",
    playerTags: "主人公（外見・服装）",
    npcTags: "NPC（1行に1人、最大3人）",
    npcHint: "例: security guard, middle-aged man, uniform",
    redrawFromReference: "現在画像を無視して描き直す",
    redrawHint:
      "オフにすると現在の場面画像を下地として使い、構図を保ったまま修正します。",
    submit: "この内容で再生成",
    cancel: "キャンセル",
  },
  turnStrip: {
    opening: "開始",
    backToLatest: "最新の場面へ",
    viewingPast: "過去の場面を表示中",
    thumbAlt: "手番 {{number}} の場面",
    rewind: "ここからやり直す",
    rewindHint:
      "この場面までの結果を残し、これより後のターンを削除して再開します",
    rewindConfirm:
      "ターン{{turn}}以降の{{count}}ターンが削除されます。この場面からやり直しますか？",
  },
  phase: {
    narrative: "物語を生成中...",
    clue_check: "行動の結果を判定中...",
    judging: "次の展開を判定中...",
    image_generation: "場面画像を生成中...",
    scene_read: "場面を読み取って絵を描いています...",
  },
  phaseStep: {
    portrait: "立ち絵を生成中...",
    partner: "攻略対象の立ち絵を生成中...",
    composite: "場面を合成中...",
  },
  anlasDetail: "固定: {{fixed}} / 購入: {{purchased}}",
  anlasBadge: "精密参照",
  anlasBadgeV5: "V5",
  anlasWarnBody:
    "精密参照が有効なため、このターンの画像生成で追加のAnlasを消費します（見積もり: {{estimate}}、1参照あたり5 Anlas）。続行しますか？",
  anlasWarnDrawBody:
    "精密参照が有効なため、この絵（{{step}}）の生成で追加のAnlasを消費します（見積もり: {{estimate}}、1参照あたり5 Anlas）。描きますか？",
  anlasWarnDrawUnreadBody:
    "精密参照が有効なため、これから描く絵の生成で追加のAnlasを消費することがあります（見積もり: {{estimate}}、1参照あたり5 Anlas）。どの絵から描くかは、場面を読み取ってから決まります。描きますか？",
  anlasWarnStartBody:
    "精密参照が有効なため、開始時の画像生成から追加のAnlasを消費します（見積もり: {{estimate}}、1参照あたり5 Anlas）。開始しますか？",
  anlasEstimateExact: "{{value}} Anlas",
  anlasEstimateRange: "{{min}}〜{{max}} Anlas",
  status: {
    active: "進行中",
    success: "成功",
    partial: "部分成功",
    failure: "失敗",
  },
};
