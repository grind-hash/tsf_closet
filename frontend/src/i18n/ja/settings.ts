export const settings = {
  title: "設定",
  gameSection: "ゲーム設定",
  novelaiSection: "NovelAI の利用",
  novelaiSectionNote:
    "NovelAI を使うときは、NovelAI の API 利用方針に合わせて、1回の操作につき絵は1枚・文章の生成は1回までにしています。補助の文章生成を NovelAI 以外へ回すと、文章の流れは以前に近い形で遊べます。",
  novelaiSectionNoteImageOnly:
    "いまの構成では、NovelAI へ送るのは絵の生成と Prompt Expander だけです（ほかの文章はすべて NanoGPT で作ります）。NovelAI の API 利用方針に合わせて、絵は1回の操作につき1枚までにしています。",
  novelaiSectionNoteNotInUse:
    "いまの構成では NovelAI を使っていません。この節の設定は、絵か文章を NovelAI で作る構成のときに使われます。",
  novelaiPreviousBehaviorOn: "以前の動き ON",
  novelaiNotInUse:
    "いまの構成では NovelAI を使っていないため、この設定は効きません。",
  openNovelaiSettings: "設定の「NovelAI の利用」を開く",
  difficulty: "難易度",
  easy: "イージー",
  easyDesc: "変身の効果が緩やか",
  normal: "ノーマル",
  normalDesc: "標準的な難易度",
  hard: "ハード",
  hardDesc: "変身の効果が激しい",
  bloomCalcMethod: "開花度の計算方式",
  bloomCalcMethodDesc: "変身による開花度の増え方を選びます",
  bloomCalcLegacy: "従来方式",
  bloomCalcLegacyDesc: "これまでと同じ増加バランス",
  bloomCalcNew: "新方式",
  bloomCalcNewDesc: "開花度が緩やかに増え、抵抗エンドに到達しやすい",
  feelingMode: "心境生成方式",
  feelingModeDesc:
    "着せ替え・行動時の心境テキストの作り方を選びます。既存プレイを変えずに従来どおりにしたい場合は「従来」のままにしてください",
  feelingModeLegacy: "従来（TSF抵抗）",
  feelingModeLegacyDesc:
    "これまでどおり、変身への抵抗・羞恥・開花の心境を基本とします",
  feelingModeGenderAware: "性別適合を考慮",
  feelingModeGenderAwareDesc:
    "メンズスーツやパジャマなど元の性別で自然な服装では、不要な違和感心境と開花増加を抑えます（キーワード判定）",
  genderCongruenceLlm: "性別適合の高度な判定（LLM）",
  genderCongruenceLlmDesc:
    "「性別適合を考慮」選択時に有効。会話の経緯から今の認識も踏まえて判定します。追加のLLM呼び出しが発生します。オフ時はキーワード判定のみです",
  nsfwMode: "NSFWモード",
  nsfwDesc: "成人向けコンテンツを有効化",
  language: "言語",
  ja: "日本語",
  jaDesc: "UIと会話を日本語で表示",
  en: "English",
  enDesc: "UIと会話を英語で表示",
  imageSection: "画像生成",
  notifySection: "通知",
  achievementNotify: "実績通知",
  achievementNotifyDesc: "実績解除時にトースト通知を表示",
  realityAttributeNotify: "現実改変の属性自動追加通知",
  realityAttributeNotifyDesc:
    "現実改変時に属性が自動追加された際にトースト通知を表示",
  realityAttributeAdded: "属性が自動追加されました",
  realityAttributeAddedMsg:
    "「{{attr}}」が属性に追加されました。調整はサイドパネルの属性欄から可能です。",
  realityAttributeAddedLink: "この通知を無効にする → 設定",
  experimentalSection: "Experimental（実験的機能）",
  experimentalPromptExpander: "Prompt Expander",
  experimentalPromptExpanderDesc:
    "自然文の指示をLLMでNovelAIプロンプトに拡張し、ゲームとは独立に画像を生成・保存できる画面をメニューに表示します",
  characterChatSection: "キャラチャット",
  characterChatEnabled: "キャラチャット",
  characterChatEnabledDesc:
    "キャラクターと1対1で会話する画面をメニューに表示し、キャラクター画面に「このキャラと話す」を出します。案内役のセレナと、過去セッションの人物も呼び出して話せます。OFF にしても、キャラクター画面（キャラクターの作成・プレイの開始）は使えます",
  experimentalSalon: "サロン経営",
  experimentalSalonDesc:
    "お客様を着せ替えで願いどおりの姿にして、サロンを経営するモード（1期は4週か12週）をメニューに表示します。接客は依頼モードと同じ仕組み（施術3手・質問2回）で、会計の満足度から売上と評判が決まります",
  experimentalHakoniwa: "箱庭",
  experimentalHakoniwaDesc:
    "下宿の住民たちのやりとりを見守る箱庭モードをメニューに表示します。ゴールや決まった目的はなく、「1日進める」で出来事を生み、変身や掟で気ままに介入できます。キャラクター画面で作ったキャラクターも住民に迎えられます",
  hakoniwaSection: "箱庭",
  hakoniwaSectionNote:
    "箱庭（実験機能）を有効にすると使われます。ここでは新しく作る世界の既定と開幕を決めます。作った世界ごとの設定は、各世界の「設定」タブで変えられます。",
  hakoniwaWebSearch: "新しい世界でWeb検索を使う",
  hakoniwaWebSearchDesc:
    "新しく作る世界で、住民との会話では必要なときに、住民どうしの出来事では1日1件を目安に、Web検索（Tavily）で最近の話題を取り入れます。送るのは話題のキーワードだけで、会話や出来事の文章は送りません。ONにするときに利用条件への同意を確認します。検索1回につきTavilyのクレジットを1消費します。世界ごとに「設定」タブで切り替えられます。",
  hakoniwaWebSearchUnavailable:
    "サーバーに TAVILY_API_KEY が設定されていないため、ONにしても検索は行われません。設定ファイル（config.env）に設定してサーバーを再起動してください。",
  hakoniwaPlayerName: "あなたの名前",
  hakoniwaPlayerNameDesc:
    "新しく作る世界で、住民があなたを呼ぶ名前です（20文字まで）。空なら名前で呼ばず「あなた」と話しかけます。世界ごとに「設定」タブで変えられます。",
  hakoniwaPlayerNamePlaceholder: "例: ユウ",
  hakoniwaPresence: "住民とあなた",
  hakoniwaPresenceKnown: "顔なじみ",
  hakoniwaPresenceKnownDesc:
    "住民は最初からあなたを知っています。会話で姿を変えると、望んだ姿なら好感度が上がり、嫌な姿なら下がります。",
  hakoniwaPresenceHidden: "見えない存在",
  hakoniwaPresenceHiddenDesc:
    "住民にはあなたが見えず、会話は「謎の声」になります。世界の違和感が育つと声の主を探りはじめます。",
  hakoniwaDissonance: "世界の違和感を使う",
  hakoniwaDissonanceDesc:
    "掟の切り替えや変身で、住民たちが世界の書き換えに気づいていきます（調査と対面は「見えない存在」の世界だけ）。世界を作る画面でも切り替えられます。",
  hakoniwaRandomPortraits: "おまかせの住民の立ち絵を続けて生成する",
  hakoniwaRandomPortraitsDesc:
    "おまかせの住民がいる世界を作ったら、開幕のあいだに、その住民の立ち絵とドレス姿を1人ずつ生成します（1人2枚）。世界を作る画面の「高度な設定」でも切り替えられます。",
  hakoniwaOpening: "世界を作ったときに開幕を流す",
  hakoniwaOpeningDesc:
    "世界を作った直後に、画面全体を使った開幕で、住民の顔ぶれと「住民とあなた」を1幕ずつ紹介します（クリックで送り、スキップできます）。各世界の「設定」タブからいつでも見返せます。",
  hakoniwaOpeningGuide: "開幕で遊び方の説明も見せる",
  hakoniwaOpeningGuideFirst: "最初の世界だけ",
  hakoniwaOpeningGuideFirstDesc:
    "はじめて世界を作ったときだけ、掟・会話と変身・1日の流れの説明を開幕に加えます。",
  hakoniwaOpeningGuideAlways: "毎回",
  hakoniwaOpeningGuideAlwaysDesc:
    "世界を作るたびに、遊び方の説明を開幕に加えます。",
  hakoniwaOpeningGuideNever: "見せない",
  hakoniwaOpeningGuideNeverDesc:
    "開幕は住民の顔ぶれと「住民とあなた」だけにします。",
  hakoniwaOpeningGuideUnused:
    "開幕を流さない設定のため、この項目は使われません。各世界の「設定」タブの「はじまりの説明をもう一度見る」では、いつでも説明つきで見られます。",
  hakoniwaWebSearchTransmission: {
    heading: "3. 送信される情報",
    paragraphs: [
      "Web検索では、会話や出来事の文章そのものは送信せず、その内容からTSF Closetが作成した検索キーワードだけをTavilyに送信します。",
      "送信した検索キーワードは、返事や出来事の「参照した情報」で確認できます。規約に反するおそれがあるとして検索を見送った場合は、その旨を返事や出来事の下に表示します。",
    ],
  },
  characterChatWebSearch: "セレナがWeb検索で調べる",
  characterChatWebSearchDesc:
    "キャラチャットで最近の出来事や現実の話題を聞かれたときだけ、セレナがWeb検索（Tavily）で調べて答えます。送るのは話題のキーワードだけで、会話の文章は送りません。性的に露骨な内容など、Tavilyの利用規約に反するおそれのある検索はしません（セレナがその旨を伝えます）。ONにするときに利用条件への同意を確認します。検索1回につきTavilyのクレジットを1消費します。",
  characterChatWebSearchUnavailable:
    "サーバーに TAVILY_API_KEY が設定されていないため、ONにしても検索は行われません。設定ファイル（config.env）に設定してサーバーを再起動してください。",
  characterChatWebSearchNovelaiOnly:
    "いまの設定では、ONにしても検索は行われません。検索するかどうかと検索語は返事とは別の文章生成で決めており、NovelAI では1回の操作につき文章生成を1回までにしているためです。「補助の文章生成」で NovelAI 以外の送り先を選ぶと検索できます。",
  characterChatWebSearchTerms: {
    title: "Web検索機能の利用について",
    summary: [
      "この機能では、利用者自身のTavily APIキーを使用します。",
      "利用にあたってはTavilyの利用規約およびAcceptable Use Policyを遵守してください。",
      "Tavilyが禁止する内容（ポルノ・露骨な性的コンテンツ等）の検索には利用できません。",
      "TSF Closetでは規約違反となる検索を抑止するため、検索を拒否または制限する場合があります。",
      "また、外部サービスから取得した検索結果の正確性・完全性等は保証されません。",
    ],
    details: "詳細な注意事項",
    intro: [
      "Web検索機能では、外部サービス「Tavily」を利用します。",
      "本機能を利用するには、利用者ご自身で取得したTavily APIキーを設定する必要があります。Tavilyの利用には、Tavilyが定める利用規約およびAcceptable Use Policy（AUP）が適用されます。",
    ],
    sections: [
      {
        heading: "1. Tavilyの利用規約の遵守",
        paragraphs: [
          "利用者は、Web検索機能を利用するにあたり、Tavilyの利用規約およびAcceptable Use Policyを遵守するものとします。",
          "Tavilyが禁止している内容について、本機能を利用して検索、取得、生成その他の処理を行うことは禁止します。",
          "これには、以下のような内容が含まれます。",
        ],
        items: [
          "ポルノまたは露骨な性的コンテンツ",
          "未成年者を性的に扱うコンテンツその他、未成年者に有害または不適切なコンテンツ",
          "違法行為を助長、支援または具体的に指南するコンテンツ",
          "差別、嫌がらせ、脅迫、暴力の扇動等を含む有害なコンテンツ",
          "個人情報、認証情報その他、Tavilyが取得または処理を制限している情報",
          "その他、Tavilyの利用規約またはAcceptable Use Policyにより禁止されている内容",
        ],
        after: [
          "禁止内容の詳細については、Tavilyの最新の利用規約およびAcceptable Use Policyを確認してください。",
        ],
      },
      {
        heading: "2. セーフガードについて",
        paragraphs: [
          "TSF Closetでは、Tavilyの利用規約に違反する検索を抑止するため、検索クエリの検査、拒否、検索内容の制限等のセーフガードを実施する場合があります。",
          "そのため、会話の内容にかかわらず、Web検索のみ実行されない場合や、検索クエリが制限・変更される場合があります。",
          "ただし、これらのセーフガードによって、すべての不適切または規約違反となる入力・検索結果を完全に検出または防止できることを保証するものではありません。",
          "利用者は、セーフガードの有無にかかわらず、Tavilyの利用規約を遵守する責任を負います。",
        ],
      },
      {
        heading: "3. 送信される情報",
        paragraphs: [
          "Web検索では、会話の文章そのものは送信せず、会話の内容からTSF Closetが作成した検索キーワードだけをTavilyに送信します。",
          "送信した検索キーワードは、セレナの返答の「調べたこと」で確認できます。規約に反するおそれがあるとして検索を見送った場合も、送信しなかったキーワードを同じ場所で確認できます。",
          "天気の取得（「セレナが天気を調べる」）では、TavilyではなくOpen-Meteoを利用し、設定された地点の情報だけを送信します。",
        ],
      },
      {
        heading: "4. APIキーおよび利用料金",
        paragraphs: [
          "Web検索には、利用者自身が取得・設定したTavily APIキーが使用されます。",
          "APIキーの管理、Tavilyアカウントの管理、API利用量、利用料金その他Tavilyとの契約に基づいて発生する事項については、利用者自身の責任で管理してください。",
          "TSF Closetは、Tavilyの利用料金、API利用上限、アカウント停止その他Tavilyとの契約に基づいて生じる事項を保証するものではありません。",
        ],
      },
      {
        heading: "5. Web検索結果について",
        paragraphs: [
          "Web検索結果は、Tavilyおよびインターネット上の第三者が提供する情報に基づいて取得されます。",
          "TSF Closetは、検索結果について、その正確性、完全性、最新性、適法性、安全性、非侵害性、適切性または特定目的への適合性を保証するものではありません。",
          "検索結果には、不正確な情報、不適切な情報、意図しない情報、第三者の権利を侵害する可能性のある情報等が含まれる場合があります。",
          "利用者は、検索結果を利用する際、自ら内容を確認し、必要に応じて一次情報その他の信頼できる情報源を確認してください。",
        ],
      },
      {
        heading: "6. 利用の制限",
        paragraphs: [
          "TSF Closetは、本規約またはTavilyの利用規約に違反する可能性があると判断した場合、Web検索の実行を拒否または制限することがあります。",
          "また、Tavilyの仕様、利用規約、Acceptable Use Policyその他外部サービスの変更に伴い、本機能の仕様または利用条件を変更する場合があります。",
        ],
      },
    ],
    consent:
      "「同意して有効にする」を選択すると、上記および詳細な注意事項に同意したものとします。",
    link: "Tavily Acceptable Use Policy",
    accept: "同意して有効にする",
    cancel: "キャンセル",
    read: "Web検索の利用条件を読む",
    close: "閉じる",
  },
  characterChatWeather: "セレナが天気を調べる",
  characterChatWeatherDesc:
    "天気や服装の相談をされたときだけ、セレナが設定された地点の今の天気を調べて答えます。天気の取得には Open-Meteo を使い、APIキーは不要です。",
  characterChatWeatherUnavailable:
    "サーバーに WEATHER_LOCATION（例: Tokyo）が設定されていないため、ONにしても天気は調べません。設定ファイル（config.env）に設定してサーバーを再起動してください。",
  adventureSection: "TSFシナリオ",
  adventureEnabled: "TSFシナリオをメニューに表示",
  adventureEnabledDesc:
    "変身後の状態から独立したノベルゲームを開始できる項目をメインメニューに表示します。OFFにするとBGMテストも含めて画面を開けなくなります。",
  adventureEnableCompositeScene: "背景と人物を同時に描く（既定）",
  adventureEnableCompositeSceneDesc:
    "新規シナリオ作成時の初期値です。ONの場合、中央の立ち絵の更新後に背景を含む合成シーンも直列で再生成するため、1ターンあたりの画像生成が2回になり待ち時間が長くなります。作成画面でシナリオごとに上書きできます。",
  experimentalPlayMemory: "プレイメモ",
  experimentalPlayMemoryDesc:
    "セッションごとの経緯とユーザーメモを以後の生成へ反映します。",
  experimentalPlayMemoryWarning:
    "プレイメモを有効にすると、チャットごとに自動メモを生成するため、従来より完了まで5秒以上長くかかる場合があります。",
  nanogptSection: "NanoGPT",
  nanogptSectionNote:
    "NanoGPT（サブスクリプションか従量課金）で生成するための設定です。サブスクリプションでは、文章は週ごとの入力トークン、画像は 1 日ごとの枚数の枠で数えます。NanoGPT で文章か画像を生成する構成のとき、または「補助の文章生成」の送り先に NanoGPT を選んでいるときに使われます。",
  nanogpt: {
    status: "接続と利用状況",
    statusDesc:
      "API キーは、設定ファイル（config.env）の NANOGPT_API_KEY に書きます。文章を NanoGPT で作るには、同じファイルに FEELING_PROVIDER=nanogpt の行も要ります。",
    statusUnset: "API キーが未設定です",
    statusUnsetDesc: "下の手順を済ませると使えるようになります。",
    statusNotUsed: "NanoGPT は使っていません",
    statusNotUsedDesc:
      "API キーは未設定です。使うときは、下の手順で準備します。",
    statusProblem: "NanoGPT で生成できない状態です",
    statusProblemDesc: "理由は下に表示しています。",
    statusInUse: "NanoGPT で生成しています",
    statusInUseDesc: "利用状況は、各画面の上端にも表示します。",
    statusNotInUse: "API キーは設定済みです",
    statusNotInUseDesc:
      "いまの構成では NanoGPT で生成していません。補助の生成だけを NanoGPT で行うときは、「補助の文章生成」の送り先に NanoGPT を選びます。",
    statusNotInUseCombinedDesc:
      "いまの構成では NanoGPT で生成していません。下の手順で、文章をすべて NanoGPT で作る使い方（推奨）に切り替えられます。補助の生成だけを NanoGPT で行うときは、「補助の文章生成」の送り先に NanoGPT を選びます。",
    combinedTitle: "文章をすべて NanoGPT で作る（推奨の使い方）",
    combinedIntro:
      "物語・心境・返答などの本文も補助の生成も NanoGPT で作り、絵は NovelAI で描く使い方です。NovelAI の文章生成の制限（1回の操作につき1回まで）がかからなくなります。絵は1回の操作につき1枚のままです。",
    combinedRestartStep:
      "TSF Closet を起動し直し、このページを読み込み直します。画面の上端の帯が「文章 NanoGPT」になれば切り替えは完了です。",
    combinedNote:
      "切り替えたあと最初に開いたときに、NanoGPT の API キー利用の同意を確かめます。この使い方では、「補助の文章生成」の送り先の設定は使われません。",
    setupCombinedIntro:
      "下の手順で、文章をすべて NanoGPT で作る使い方（推奨）の準備ができます。API キー（NANOGPT_API_KEY=）に加えて、FEELING_PROVIDER=nanogpt の行が要ります。",
    setupCombinedRestartStep:
      "TSF Closet を起動し直し、このページを読み込み直します。上の表示が「NanoGPT で生成しています」に、画面の上端の帯が「文章 NanoGPT」になれば準備は完了です。",
    setupCombinedNote:
      "起動し直したあと最初に開いたときに、NanoGPT の API キー利用の同意を確かめます。補助の生成だけを NanoGPT で行うとき（本文は NovelAI のまま）は、FEELING_PROVIDER=nanogpt の行を書かずに NANOGPT_API_KEY= だけを書き足し、起動し直してから「補助の文章生成」の送り先に NanoGPT を選びます。",
    usageTokens: "入力トークン（今週）",
    usageTokensValue: "{{used}} / {{limit}}（リセットは {{reset}}）",
    usageImages: "画像の残り（今日）",
    usageImagesValue: "{{remaining}} / {{limit}} 枚（リセットは {{reset}}）",
    usageCost: "料金",
    usageCostValue: "従量課金なら約 {{reference}}／請求 {{charged}}",
    usageUnknown: "読めていません",
    usageLoading: "読み込み中…",
    keyKind: "API キーの種類",
    keySubscriptionOnly:
      "Subscription only（枠を使い切っても残高から支払われません）",
    keyOverflow: "残高からも支払うキー",
    keyPayg: "従量課金のキー（文章は NanoGPT の残高から支払われます）",
    keyPaygNote:
      "この API キーでは、文章はどのモデルでも、生成のたびに NanoGPT の残高から支払われます（今週の入力トークンの枠は使いません）。画像は、サブスクリプションを契約していて対象のモデルなら 1 日の枠を使い、それ以外は 1 枚ごとに残高から支払われます。モデルごとの単価は、モデルの選択欄と「ほかのモデルを探す」で確かめられます。",
    usageCostPaygValue: "請求 {{charged}}",
    keyOverflowWarning:
      "この API キーは、サブスクリプションの枠を使い切ると NanoGPT の残高から支払われます。枠を超えた請求を避けたいときは、NanoGPT で「Subscription only」の API キーを作り直し、NANOGPT_API_KEY を書き換えてください。",
    refresh: "利用状況を読み直す",
    refreshing: "読み直しています…",
    refreshDone: "{{time}} 時点の数字です。",
    restartStep:
      "TSF Closet を起動し直し、このページを読み込み直します。上の表示が「API キーは設定済みです」か「NanoGPT で生成しています」になれば準備は完了です。",
    textModel: "文章モデル",
    textModelDesc: "NanoGPT で文章を生成するモデルです。",
    textModelNote:
      "モデルによっては、成人向けの内容を控えめに書いたり、断ったりすることがあります。",
    defaultMark: "（既定）",
    inputMultiplier: "（入力トークン {{multiplier}} 倍）",
    inputMultiplierShort: "（入力 {{multiplier}} 倍）",
    inputMultiplierNote:
      "{{model}} は入力トークンを {{multiplier}} 倍で数えるので、週の枠が {{multiplier}} 倍の速さで減ります。",
    visionNote:
      "いまの絵を読む生成（通常プレイで次の絵のプロンプトを作るとき）だけは、絵を読める {{model}} を使います。",
    visionNoteMultiplier:
      "いまの絵を読む生成（通常プレイで次の絵のプロンプトを作るとき）だけは、絵を読める {{model}} を使います（入力トークンは {{multiplier}} 倍で数えます）。",
    imageModel: "画像モデル",
    imageModelDesc: "NanoGPT で絵を描くモデルです。",
    editMark: "（いまの絵を元に描き変え）",
    pricePerImage: "（従量課金なら 1 枚 約 {{amount}}）",
    pricePerImageShort: "約 {{amount}}/枚",
    imageModelNote:
      "いまの絵を元に描き変えられるのは {{model}} だけで、衣装の画像を添える機能も {{model}} のときだけ使えます。ほかのモデルは毎回プロンプトから絵を描き、通常プレイではいまの絵を読んで次のプロンプトを作ります。表情の差分は、どのモデルを選んでいても {{model}} で描きます。成人向けの扱いはモデルによって違います。",
    notInUse:
      "いまの構成では NanoGPT で生成していないため、この設定は効きません。",
    imageNotInUse:
      "いまの構成では NanoGPT で画像を生成していないため、この設定は効きません。",
    saveFailed:
      "保存できませんでした。TSF Closet のサーバーにつながらなかった可能性があります。少し待ってから、もう一度選んでください。",
    saveRejected: "{{model}} を選べませんでした。{{reason}}",
    reasonNotFound:
      "NanoGPT の一覧に見つかりません。提供が終わった可能性があります。",
    reasonListUnavailable:
      "NanoGPT の一覧を読み込めず、使えるモデルかを確かめられませんでした。少し待ってから、もう一度選んでください。",
    saving: "保存しています…",
    modelsLoadFailed: "モデルの一覧を読み込めませんでした。",
    modelsReload: "一覧を読み直す",
    modelsReloading: "読み直しています…",
    groupVerified: "確認済みのモデル",
    groupCustom: "自分で選んだモデル",
    manageCustom: "自分で選んだモデルを整理（{{count}}）",
    removeCustom: "{{model}} を選択欄から消す",
    removeCustomNote: "消したモデルは「ほかのモデルを探す」からまた選べます。",
    removeCustomInUse: "選択中のモデルは、ほかのモデルに切り替えると消せます。",
    removeCustomFailed:
      "{{model}} を消せませんでした。TSF Closet のサーバーにつながらなかった可能性があります。少し待ってから、もう一度お試しください。",
    removeCustomRejected:
      "{{model}} は生成に使うモデルとして選ばれているため、消せませんでした。このページを読み込み直し、ほかのモデルに切り替えてから消してください。",
    unverifiedMark: "（未確認）",
    notIncludedMark: "（サブスクリプション対象外）",
    notIncludedSelected:
      "{{model}} はサブスクリプションの対象外のため、いまの API キー（Subscription only）では使えません。ほかのモデルを選んでください。",
    unverifiedNote:
      "{{model}} は、TSF Closet で動作を確かめていないモデルです。形式が崩れたり、内容を断られたりすることがあります。",
    imageUnverifiedNote:
      "{{model}} は、TSF Closet で動作を確かめていないモデルです。毎回プロンプトから描き、同じ seed での描き直しには使いません。",
    imagePriceNote:
      "選択肢の料金は従量課金のときの目安で、サブスクリプションの枠の中なら請求されません。",
    imageNotIncludedNote:
      "{{model}} はサブスクリプションの対象外のモデルです。1 枚ごとに NanoGPT の残高から支払われ、今日の画像の枠は使いません。",
    imagePriceNotePayg:
      "選択肢の料金は 1 枚あたりの料金で、NanoGPT の残高から支払われます。",
    textPriceNote:
      "{{model}} の単価は、100 万トークンあたり入力 {{prompt}}／出力 {{completion}} です。",
    picker: {
      open: "ほかのモデルを探す",
      openUnavailable:
        "NanoGPT の API キーを設定し、利用に同意すると、一覧から探せます。",
      textTitle: "文章モデルを探す",
      imageTitle: "画像モデルを探す",
      close: "閉じる",
      search: "名前や ID で検索",
      sort: "並び順",
      sortName: "名前順",
      sortPriceText: "入力の単価が安い順",
      sortPriceImage: "単価が安い順",
      filter: "絞り込み",
      filterAll: "すべて",
      filterVerified: "確認済み",
      filterIncluded: "サブスクリプションの対象",
      filterSelectable: "選べるモデル",
      chip: "{{label}} {{count}}",
      current: "選択中",
      verified: "確認済み",
      unverified: "未確認",
      defaultModel: "既定",
      inputMultiplier: "入力 {{multiplier}} 倍",
      edit: "描き変え",
      paidFromBalance: "残高から支払い",
      textPrice: "入力 {{prompt}}／出力 {{completion}}",
      imagePrice: "{{amount}}/枚",
      reasonPrice: "単価を読み取れないため選べません。",
      reasonSizes:
        "縦長・横長・正方形の大きさを読み取れないか、4K 以上の大きな絵しか描けないため選べません。",
      reasonNeedsImage:
        "絵の入力が要るモデル（描き変え・拡大用）のため選べません。",
      reasonVector: "ベクター画像を返すモデルのため選べません。",
      reasonNotIncluded:
        "サブスクリプションの対象外です。Subscription only の API キーでは使えません。",
      noteUnverified:
        "「未確認」は、TSF Closet で動作を確かめていないモデルです。形式が崩れたり、内容を断られたりすることがあります。成人向けの扱いもモデルによって違います。",
      noteTextPrice: "単価は、100 万トークンあたりの従量課金の料金です。",
      noteImage:
        "未確認の画像モデルは毎回プロンプトから描きます（同じ seed での描き直しと、いまの絵を元にした描き変えには使いません）。単価は 1 枚あたりの従量課金の料金です。",
      noteSubscription: "サブスクリプションの枠の中なら請求されません。",
      loading: "一覧を読み込んでいます…",
      loadFailed:
        "NanoGPT の一覧を読み込めませんでした。確認済みのモデルだけを表示しています。",
      stale:
        "一覧を読み直せませんでした。{{time}} 時点の一覧を表示しています。",
      fetchedAt: "{{time}} 時点の一覧です。",
      reload: "一覧を読み直す",
      reloading: "読み直しています…",
      empty: "当てはまるモデルがありません。",
      more: "さらに表示（残り {{count}} 件）",
    },
  },
  auxTextProvider: "補助の文章生成",
  auxTextProviderDesc:
    "本文（物語・心境・返答など）以外で NovelAI へ送っている文章生成（計画・判定・画像用のタグへの変換・要約・JSON の修復など）を、選んだ送り先で行います。本文は NovelAI のままです。",
  auxTextProviderDetailsSummary: "NovelAI のままにしたときの動き",
  auxTextProviderDetailsPolicy:
    "NovelAI で文章を生成しているときは、NovelAI の API 利用方針に合わせ、ここで送り先を選ぶまで好みメモリの生成を止めています。",
  auxTextProviderDetailsFlow:
    "通常プレイ・キャラチャット・TSFシナリオ・サロン経営・箱庭は止めず、1回の操作で文章生成が1回になる流れ（心境や会話の要約をボタンで作る、TSFシナリオの絵は「絵を描く」の最初の1回で場面を読み取る、サロン経営の施術は「お客様に見せる」で反応を受け取る、箱庭の変身への反応は「反応を見る」で作る）に変わります。",
  auxTextProviderDefault: "NovelAI のまま",
  auxTextProviderDefaultDesc:
    "これまでどおり、補助の生成も NovelAI で行います。",
  auxTextProviderOpenrouter: "OpenRouter",
  auxTextProviderOpenrouterDesc:
    "OpenRouter のモデルで生成します。使った分だけ API 料金がかかります。",
  auxTextProviderOpenrouterNotReady:
    "OpenRouter の準備が済んでいないため、補助の生成も NovelAI で行っています。下の「OpenRouter の準備」の手順を行ってください。",
  auxTextProviderLmstudio: "LM Studio",
  auxTextProviderLmstudioDesc:
    "自分の PC で動かす LM Studio で生成します。API 料金はかかりません。",
  auxTextProviderLmstudioNotReady:
    "LM Studio の準備が済んでいないため、補助の生成も NovelAI で行っています。下の「準備する」を押してください。",
  auxTextProviderSelfhost: "自分のサーバー（LiteLLM）",
  auxTextProviderSelfhostDesc:
    "自分で動かしている LiteLLM Proxy で生成します。",
  auxTextProviderSelfhostNotReady:
    "自分のサーバー（LiteLLM）の準備が済んでいないため、補助の生成も NovelAI で行っています。下の「自分のサーバー（LiteLLM）の準備」の手順を行ってください。",
  auxTextProviderNanogpt: "NanoGPT",
  auxTextProviderNanogptDesc:
    "NanoGPT のサブスクリプションで生成します。枠の中なら追加の料金はかかりません。",
  auxTextProviderNanogptNotReady:
    "NanoGPT の準備が済んでいないため、補助の生成も NovelAI で行っています。下の「NanoGPT の準備」の手順を行ってください。",
  configSetup: {
    statusReady: "設定済み",
    statusUnset: "未設定",
    unsetDesc: "下の手順を済ませると使えるようになります。",
    readyNotSelected: "この送り先を選ぶと、補助の生成に使われます。",
    models: "モデル: {{models}}",
    baseUrl: "つなぎ先: {{url}}",
    fileStep:
      "設定ファイル（config.env）に次の内容を書き足します。同じ名前の行がすでにあるときは、その行を書き換えます。",
    restartStep:
      "TSF Closet を起動し直し、このページを読み込み直します。上の表示が「設定済み」になれば準備は完了です。",
    openrouter: {
      title: "OpenRouter の準備",
      intro:
        "OpenRouter は、いろいろな会社のモデルを 1 つの API キーで使えるサービスです。設定ファイルの OPENROUTER_LLM_MODEL に書いたモデルで生成します。使った分だけ API 料金がかかり、料金の表示に加わります。モデルによっては、成人向けの内容を断ることがあります。",
      keyStep: "OpenRouter で API キーを作ります。",
      openKeyPage: "OpenRouter の API キーのページを開く",
      editStep:
        "書き足した OPENROUTER_API_KEY= の後ろに、作った API キーを入れます。",
      note: "OPENROUTER_LLM_MODEL のモデル名は例です。OpenRouter にあるモデルの名前に書き換えられます。",
    },
    selfhost: {
      title: "自分のサーバー（LiteLLM）の準備",
      intro: "LiteLLM Proxy を自分で動かしている方向けです。",
      editStep:
        "LITELLM_BASE_URL を LiteLLM Proxy のアドレスに、2 つのモデル名を LiteLLM Proxy に登録している名前に書き換えます。LiteLLM Proxy に API キーを設定していないときは、LITELLM_API_KEY の行は要りません。",
      note: "補助の生成では、LITELLM_LLM_MODEL と LITELLM_FEELING_MODEL の両方を、生成の種類によって使い分けます。",
    },
    nanogpt: {
      title: "NanoGPT の準備",
      intro:
        "NanoGPT は、月額のサブスクリプションで文章と画像のモデルを使えるサービスです。補助の生成は、設定の「NanoGPT」で選んだ文章モデルで行い、サブスクリプションの週の入力トークンの枠を使います。モデルによっては、成人向けの内容を控えめに書いたり、断ったりすることがあります。",
      keyStep:
        "NanoGPT で API キーを作ります。キーの種類を「Subscription only」にしておくと、枠を使い切っても残高から支払われません。",
      openKeyPage: "NanoGPT の API キーのページを開く",
      editStep:
        "書き足した NANOGPT_API_KEY= の後ろに、作った API キーを入れます。",
      note: "NanoGPT のサブスクリプションは個人での利用が前提です。1 つの API キーを何人かで使う使い方には向きません。",
    },
  },
  lmstudio: {
    title: "LM Studio の準備",
    intro:
      "LM Studio は、自分の PC で文章生成のモデルを動かす無料のアプリです。速さは PC の性能しだいです。モデルによっては、成人向けの内容を控えめに書いたり、断ったりすることがあります。下の手順のうち、ここでできるものは「準備する」ボタンでまとめて進められます。",
    speedGuideSummary: "速さの目安（参考値）",
    speedGuideDesc:
      "通常プレイで指示を送ってから絵が出るまでにかかった時間の目安です。PC の構成・モデル・指示の長さで変わります。",
    speedGuideModel: "モデル: {{model}}",
    speedGuideModelDefault: "モデル: {{model}}（既定）",
    speedGuideRoomyTime: "約 20 秒",
    speedGuideRoomySpec:
      "CPU Intel Core i9-12900K／メモリ 128 GB（余裕のある状態）／GPU RTX 3070",
    speedGuideGpuTime: "約 30 秒",
    speedGuideGpuSpec: "CPU Intel Core i9-12900K／メモリ 32 GB／GPU RTX 3070",
    speedGuideCpuTime: "約 1 分",
    speedGuideCpuSpec: "CPU Intel Core i9-12900K／メモリ 16 GB／GPU なし",
    speedGuideIgpuTime: "約 20 秒",
    speedGuideIgpuSpec:
      "CPU AMD Ryzen 7 7840HS／メモリ 32 GB／GPU AMD Radeon 780M（内蔵）",
    speedGuideSmallTime: "約 30 秒",
    speedGuideSmallSpec:
      "CPU Intel Core i3-5010U（2.10 GHz）／メモリ 16 GB／GPU なし",
    speedGuideSmallNote:
      "小さいモデルのため、指示した内容に沿いにくくなります。",
    speedGuideOtherModel:
      "既定以外のモデルは、LM Studio でダウンロードしておくと、下の「使うモデル」で選べます。",
    location: "LM Studio を動かす場所",
    locationLocal: "この PC",
    locationLocalDesc: "TSF Closet と同じ PC で LM Studio を動かします。",
    locationRemote: "LAN 内の別の PC",
    locationRemoteDesc:
      "家の中の別の PC で LM Studio を動かし、ネットワーク越しに使います。",
    model: "使うモデル",
    modelIsRecommended: "既定のモデルです。",
    modelRecommendedIs: "既定のモデルは {{name}} です。",
    url: "別の PC の URL",
    urlPlaceholder: "http://192.168.1.20:1234",
    urlHint:
      "別の PC の IP アドレスとポート番号を入力します。IP アドレスは、別の PC のコマンドプロンプトで ipconfig を実行すると「IPv4 アドレス」に出ます。",
    token: "API トークン",
    tokenPlaceholder: "sk-lm-…",
    tokenPlaceholderSet: "変えるときだけ入力",
    tokenSet: "設定済み",
    tokenUnset: "未設定",
    tokenFromEnv: "設定ファイルの LMSTUDIO_API_KEY を使用中",
    tokenHint:
      "保存したトークンは画面に表示されません。「準備する」を押したときにも保存されます。",
    tokenSave: "トークンを保存",
    tokenClear: "トークンを消す",
    localAuthSummary: "LM Studio で認証をオンにしている場合",
    localAuthHint:
      "LM Studio の Developer → Local Server → Server Settings で「Require Authentication」をオンにしているときだけ、「Manage Tokens」で作ったトークンを入力します。",
    prepare: "準備する",
    processing: "準備しています…",
    refresh: "状態を確かめ直す",
    copy: "コピー",
    copied: "コピーしました",
    openDownloadPage: "LM Studio の入手先を開く",
    stepsTitle: "手順",
    stepStateDone: "済み",
    stepStateActive: "実行中",
    stepStateTodo: "まだ",
    stepInstallLocal: "LM Studio を入れて、1 回起動する",
    stepInstallLocalDesc:
      "インストールして 1 回起動すると、ここから操作できるようになります。起動したら「状態を確かめ直す」を押してください。",
    stepInstallRemote: "別の PC に LM Studio を入れて、1 回起動する",
    stepServerLocal: "LM Studio のサーバーを起動する",
    stepServerLocalDesc: "「準備する」ボタンで起動できます。",
    stepServerRemote: "別の PC でサーバーを起動する",
    stepServerRemoteDesc:
      "別の PC のコマンドプロンプト（または PowerShell）で、次のコマンドを実行します。Windows のファイアウォールの確認が出たら、プライベート ネットワークを許可してください。",
    stepAuthRemote: "別の PC で認証をオンにして、トークンを作る（おすすめ）",
    stepAuthRemoteDesc:
      "別の PC の LM Studio で Developer → Local Server → Server Settings を開き、「Require Authentication」をオンにします。続けて「Manage Tokens」→「Create new token」でトークンを作り、コピーします。",
    stepAuthRemoteNote:
      "認証をオフのままでも使えますが、同じネットワークにいる人なら誰でもその LM Studio を使えます。",
    stepConnectRemote: "URL とトークンを入力する",
    stepDownload: "モデルをダウンロードする",
    stepDownloadDesc:
      "「準備する」ボタンでダウンロードできます（既定のモデルは約 6.3 GB。状況により 1 時間以上かかることがあります）。",
    stepDownloadProgress: "{{percent}}%（{{done}} / {{total}} GB）",
    stepDownloadPaused:
      "ダウンロードが一時停止しています。LM Studio で再開してください。",
    stepLoad: "モデルを読み込む",
    stepLoadDesc:
      "長いプロンプトが入るよう、コンテキスト長 {{length}} で読み込みます。",
    stepLoadReduced:
      "コンテキスト長 {{length}} で読み込んでいます。メモリが足りないと短くなり、長いプロンプトが入りきらないことがあります。",
    stepTest: "確認の生成をする",
    stepTestDesc: "短い文章を 1 回生成して、使えることを確かめます。",
    manualSummary: "うまくいかないとき（手で実行するコマンド）",
    manualLocalDesc:
      "コマンドプロンプト（または PowerShell）で、上から順に実行します。終わったら「状態を確かめ直す」を押してください。",
    manualRemoteDesc:
      "別の PC のコマンドプロンプト（または PowerShell）で、上から順に実行します。終わったら「状態を確かめ直す」を押してください。",
    bannerChecking: "状態を確かめています",
    bannerBusy: "準備しています",
    bannerReady: "利用できます",
    bannerReadyDesc: "{{model}}（コンテキスト長 {{length}}）",
    bannerReadyDescNoLength: "{{model}}",
    bannerReadyNotSelected: "この送り先を選ぶと、補助の生成に使われます。",
    bannerNeedsUrl: "別の PC の URL を入力してください",
    bannerNeedsUrlDesc: "手順 4 の欄に入力して、「準備する」を押します。",
    bannerNotInstalled: "LM Studio が見つかりません",
    bannerNotInstalledDesc:
      "LM Studio を入れて 1 回起動してから、「状態を確かめ直す」を押してください。",
    bannerStopped: "LM Studio のサーバーが起動していません",
    bannerStoppedDesc: "「準備する」を押すと起動します。",
    bannerUnreachable: "別の PC の LM Studio に届きません",
    bannerUnreachableDesc:
      "別の PC でサーバーを起動しているか、URL が合っているかを確かめてください。",
    bannerUnauthorized: "認証が必要です",
    bannerUnauthorizedNoToken:
      "LM Studio で認証がオンになっています。API トークンを入力してください。",
    bannerUnauthorizedWrongToken:
      "API トークンが違います。LM Studio で作ったトークンを入れ直してください。",
    bannerUnexpected: "LM Studio から想定外の応答がありました",
    bannerUnexpectedDesc: "つなぎ先が LM Studio のサーバーか確かめてください。",
    bannerIncomplete: "準備の途中です",
    bannerIncompleteDesc: "「準備する」を押すと、残りの手順を進めます。",
    bannerDownloading: "モデルをダウンロードしています",
    bannerFailed: "準備できませんでした",
    bannerFailedHint:
      "うまくいかないときは、「状態を確かめ直す」を押すか、ページを読み込み直してから試してみてください。",
    actionSaving: "入力を保存しています",
    actionChecking: "LM Studio の状態を確かめています",
    actionStarting: "LM Studio のサーバーを起動しています",
    actionDownloading: "モデルをダウンロードしています",
    actionLoading: "モデルを読み込んでいます（1 分ほどかかることがあります）",
    actionTesting: "確認の生成をしています",
    errors: {
      lmstudio_url_invalid:
        "URL の形が正しくありません。http://192.168.1.20:1234 のように入力してください。",
      lmstudio_url_not_local:
        "LAN 内のアドレスだけを指定できます（インターネット上のサーバーは指定できません）。",
      lmstudio_url_unspecified:
        "0.0.0.0 は待ち受け用のアドレスです。別の PC の IP アドレスを入力してください。",
      lmstudio_not_configured: "別の PC の URL が入力されていません。",
      lmstudio_unreachable:
        "LM Studio のサーバーに届きませんでした。サーバーが起動しているか確かめてください。",
      lmstudio_timeout: "LM Studio からの応答が時間内に返りませんでした。",
      lmstudio_unauthorized: "API トークンが違うか、入力されていません。",
      lmstudio_model_not_found:
        "モデルが見つかりませんでした。モデルの名前を確かめてください。",
      lmstudio_model_not_downloaded: "モデルがまだダウンロードされていません。",
      lmstudio_empty_response:
        "モデルから空の応答が返りました。もう一度試すか、別のモデルを選んでください。",
      lmstudio_cli_not_found:
        "LM Studio が見つかりません。LM Studio を入れて 1 回起動してください。",
      lmstudio_start_failed:
        "サーバーを起動できませんでした。LM Studio を開いてから、もう一度お試しください。",
      lmstudio_not_local: "サーバーの起動は「この PC」のときだけ行えます。",
      lmstudio_download_failed:
        "ダウンロードに失敗しました。空き容量とネットワークを確かめて、もう一度お試しください。",
      lmstudio_download_paused:
        "ダウンロードが一時停止しています。LM Studio で再開してから、もう一度「準備する」を押してください。",
      lmstudio_download_unsupported:
        "この LM Studio はここからのダウンロードに対応していません。LM Studio でモデルをダウンロードしてから、もう一度お試しください。",
      lmstudio_unexpected:
        "LM Studio から想定外の応答がありました。つなぎ先が LM Studio のサーバーか確かめてください。",
      lmstudio_error: "LM Studio でエラーが起きました: {{message}}",
      unknown: "エラーが起きました: {{message}}",
    },
  },
  auxTextProviderUnusedChip: "いまの構成では使いません",
  auxTextProviderPurpose:
    "文章を NovelAI で作る使い方（FEELING_PROVIDER=novelai）のときに、本文以外の補助の文章生成（計画・判定・画像用のタグへの変換・要約など）だけを別の送り先へ回す設定です。",
  auxTextProviderUnused:
    "いまは NovelAI で文章を生成していないので、ここで選ぶものはありません。",
  auxTextProviderUnusedNanogpt:
    "いまは文章をすべて NanoGPT で作っている（FEELING_PROVIDER=nanogpt）ので、補助の生成も NanoGPT で行います。ここで選ぶものはありません。",
  novelaiAutoGeneration: "NovelAI でも以前の動きを使う",
  novelaiAutoGenerationChip: "要注意",
  novelaiAutoGenerationCaution:
    "ON にすると、NovelAI のアカウントが利用停止などの対象になるおそれがあります。",
  novelaiAutoGenerationDesc:
    "NovelAI を使っているときは、NovelAI の API 利用方針に合わせて、絵は「描く」を1回押すごとに1枚だけ描き、NovelAI の文章生成は1回の操作につき1回だけ行います（好みメモリの生成は止めます）。ON にすると、以前のバージョンと同じく、場面に応じた自動の生成やまとめての生成も行い、好みメモリの生成も使えます。",
  novelaiAutoGenerationWarning:
    "NovelAI の API 利用方針では、生成のたびに人が操作して始めることが求められています。ON にしたときの動きはこの方針に沿わないものを含むため、NovelAI のアカウントが利用停止などの対象になるおそれがあります。",
  novelaiAutoGenerationDisclaimer:
    "この設定を ON にして利用したことで生じた損害等について、TSF Closet および作者は一切の責任を負いません。",
  novelaiAutoGenerationConfirmTitle: "以前の動きに戻しますか？",
  novelaiAutoGenerationConfirmBody:
    "内容を確かめたうえで、ご自身の判断で選んでください。設定はいつでも OFF に戻せます。",
  novelaiAutoGenerationConfirm: "ON にする",
  novelaiAutoGenerationCancel: "やめる",
  experimentalSurroundings: "周囲状況画像の生成",
  experimentalSurroundingsDesc:
    "行動指示の後に周囲の状況を描写した画像を追加生成します。現在は停止中です（NovelAI の方針で、1回の操作で描くのは1枚までのため）。",
  experimentalSurroundingsPeople: "周囲画像に通行人を含める",
  experimentalSurroundingsPeopleDesc:
    "周囲状況画像にリアクションする通行人（2‐3人）を描写します。",
  experimentalClothingColor: "服の色の一貫性を保つ",
  experimentalClothingColorDesc:
    "変身時に服の色を必ず指定し、行動時に色が変わらないようにします。",
  respectClothingLayers: "衣装の重なりを考慮",
  respectClothingLayersDesc:
    "通常着用中の外衣で、下着や覆われた身体属性が見えないようにします。透ける素材やめくれ・脱衣を明示した場合は、その指定範囲を反映します。",
  linkChatToImage: "画像とチャットを連動",
  linkChatToImageDesc:
    "画像履歴をめくるとき、対応するチャットメッセージまでスクロールします。",
  enableMultiplePeople: "複数人表示（実験的）",
  enableMultiplePeopleDesc:
    "画像生成時に複数のキャラクターを表示できるようにします。ONにすると、指示に基づいてLLMが人数を自動判断します。",
  historyLookbackCount: "履歴遡及件数",
  historyLookbackCountDesc:
    "プロンプト生成時に参照する直近の履歴件数（5〜40、既定 15）。多いほど一貫性が増しますが、トークン消費が増えます。",
  historyLookbackTargets: "履歴遡及を利用する対象",
  historyLookbackTargetsDesc:
    "選択した操作のプロンプトに、指定件数の直近の指示・発言を反映します。",
  historyLookbackTargetAction: "行動",
  historyLookbackTargetConversation: "会話",
  historyLookbackTargetDressUp: "着せ替え",
  historyLookbackTargetRealityAlter: "現実改変",
  novelaiTextModel: "NovelAI テキストモデル",
  novelaiTextModelDesc:
    "テキスト生成（心境・プロンプト拡張・会話など）に使用するNovelAIモデルを選択します。Opusプラン限定です。",
  novelaiTextModelPromptExpanderOnly:
    "いまの構成では文章を NanoGPT で作っているため、このモデルは Prompt Expander にだけ使われます。",
  novelaiTextModelGlm: "GLM 4.6（デフォルト）",
  novelaiTextModelXialong: "Xialong v1（実験的）",
  novelaiImageModelNsfw: "画像生成モデル (NSFW)",
  novelaiImageModelNsfwDesc:
    "NSFWモードがONのときに使用するNovelAI画像モデルを選択します。V5 Full（節約）は消費が約4割少ない代わりに、マスクなしの生成ではネガティブプロンプトが反映されません。",
  novelaiImageModelSfw: "画像生成モデル (非NSFW)",
  novelaiImageModelSfwDesc:
    "NSFWモードがOFFのときに使用するNovelAI画像モデルを選択します。",
  novelaiImageModelV45Full: "NAI Diffusion V4.5 Full（デフォルト）",
  novelaiImageModelV5Full: "NAI Diffusion V5 Full",
  novelaiImageModelV5FullEconomy: "NAI Diffusion V5 Full（節約）",
  novelaiImageModelV45Curated: "NAI Diffusion V4.5 Curated（デフォルト）",
  novelaiImageModelV5Curated: "NAI Diffusion V5 Curated",
  novelaiUsageTitle: "V5 利用上限",
  novelaiUsageDesc:
    "NAI Diffusion V5 の残り生成量です。生成のたびに減少し、使い切った後の生成はAnlasを消費します。",
  dataSection: "データ",
  reset: "設定を初期化",
  resetDesc: "すべての設定を初期値に戻します",
  resetConfirm: "設定を初期値に戻しますか？",
  displaySection: "表示設定",
  fontFamily: "フォント",
  fontFamilyDesc: "アプリ全体の表示フォントを変更します",
  fontPreview: "あいうえおABCDEFG 0123456789 変身×着せ替え",
  confirmFavoriteRemove: "お気に入り削除の確認",
  confirmFavoriteRemoveDesc:
    "お気に入り一覧から外すときに確認メッセージを表示します。「次回から表示しない」でオフにした場合も、ここで再度オンにできます",
  gallerySalonSessions: "ギャラリーの「すべて」にサロン経営の接客を含める",
  gallerySalonSessionsDesc:
    "サロン経営で接客したお客様のセッションを、ギャラリーの「すべて」にも並べます。オフでも「サロン経営」の絞り込みで見られます。サロン経営を使っていなければ影響しません",
  fontSystem: "システムフォント",
  fontSystemDesc: "OS標準のUIフォントを使用",
  fontBrowserDefault: "ブラウザのデフォルト",
  fontBrowserDefaultDesc: "ブラウザの設定に従う",
  fontBizUDGothicDesc: "ユニバーサルデザイン ゴシック体",
  fontNotoSansJPDesc: "Google製 日本語ゴシック体",
  fontBizUDMinchoDesc: "ユニバーサルデザイン 明朝体",
  fontInterDesc: "モダンな英語用サンセリフ",
  fontRobotoMonoDesc: "等幅フォント（英語）",
  newSettingsScreen: "新しい設定画面を利用",
  classicDeprecated:
    "従来の設定画面は {{version}} で削除する予定です。検索とカテゴリのある新しい設定画面をお使いください。",
  classicSwitchToNew: "新しい設定画面に切り替える",
  searchPlaceholder: "設定を検索…",
  searchAria: "設定項目を検索",
  searchClear: "検索をクリア",
  searchNoResults: "「{{query}}」に一致する設定はありません",
  categoryNavLabel: "設定のカテゴリ",
  selfProfile: {
    sectionTitle: "自分自身モードで利用するキャラ設定",
    inputLabel: "利用したい性格を教えてください",
    inputPlaceholder:
      "例：20代の大学生で、アニメと読書が好き。性格はおっとりしている。",
    generateButton: "性格を自動生成",
    generating: "生成中...",
    generateError: "性格の生成に失敗しました",
    saved: "キャラ設定を保存しました",
    saveError: "キャラ設定の保存に失敗しました",
    displayName: "表示名",
    displayNamePlaceholder: "チャットに表示される名前",
    personality: "性格",
    reactionStyle: "リアクションスタイル",
    reactionStyles: {
      default: "デフォルト",
      bold: "大胆",
      gentle: "穏やか",
      cheerful: "明るい",
      shy: "恥ずかしがり",
      calm: "冷静",
      passionate: "情熱的",
    },
    pronoun: "一人称",
    gender: "性別",
    genders: {
      man: "男性",
      woman: "女性",
    },
    interests: "趣味・興味",
    interestsPlaceholder: "カンマ区切りで入力（例：アニメ, ゲーム, 読書）",
    tsfAttitude: "TSFへの態度",
    saving: "保存中...",
    saveButton: "キャラ設定を保存",
    currentProfile: "現在のキャラ設定",
    editButton: "編集する",
  },
  memory: {
    sectionTitle: "好みメモリ",
    description:
      "直近のプレイセッションから要約・称号を生成し、好みのシチュエーションや性的嗜好をテキストとしてゲームに保存します。保存されたメモリは、着せ替え・現実改変・行動の生成時に最優先の指示として扱われ、より望ましいシチュエーションの生成ができる可能性があります。",
    sessionCountLabel: "対象とする直近のセッション数",
    sessionCountAll: "全件",
    regenerateLabel: "生成済みの要約と称号も再生成する",
    generateButton: "メモリを生成",
    confirmTitle: "メモリ生成の確認",
    confirmDescription:
      "選択したセッションの要約・称号を一括生成し、その内容から好みのシチュエーションを分析してメモリテキストとして保存します。",
    confirmRegenerateNote: "生成済みの要約・称号も再生成します。",
    confirmEstimate: "推定所要時間: 約{{minutes}}分（{{count}}件 × 約20秒）",
    confirmStart: "生成を開始",
    confirmCancel: "キャンセル",
    progressTitle: "メモリ生成中...",
    phaseSummarizing: "要約・称号を生成中",
    phaseAnalyzing: "好み・性的嗜好を分析中",
    phaseMerging: "分析結果を統合中",
    progressStatus: "{{processed}} / {{total}} 件処理済み",
    progressAnalyzing: "{{processed}} / {{total}} チャンク処理済み",
    progressMerging: "分析結果をまとめています...",
    progressCurrent: "処理中のセッション: {{sessionId}}",
    progressCancel: "キャンセル",
    progressCancelling: "キャンセル中...",
    downloadAnalysis: "LLM分析用データ",
    downloadAnalysisPreparing: "分析データ準備中...",
    downloadAnalysisDownloading: "保存中...",
    downloadAnalysisHint:
      "各チャンクへ送信する指示と分析結果をダウンロードします。プレイ履歴や嗜好情報を含むため、共有先にご注意ください。",
    downloadAnalysisPreparingHint: "チャンクの準備完了後にダウンロードできます",
    downloadAnalysisError: "分析用データのダウンロードに失敗しました",
    statusCompleted: "メモリの生成が完了しました",
    statusCompletedWithErrors:
      "メモリの生成が完了しました（一部のセッションでエラーが発生しました）",
    statusFailed: "メモリの生成に失敗しました",
    statusCancelled: "メモリの生成をキャンセルしました",
    textAreaLabel: "メモリ内容（編集可能）",
    textAreaPlaceholder:
      "生成されたメモリがここに表示されます。自由に編集できます。",
    saveButton: "メモリを保存",
    saving: "保存中...",
    saved: "メモリを保存しました",
    saveError: "メモリの保存に失敗しました",
    startError: "メモリ生成の開始に失敗しました",
    statusFetchError: "進捗の取得に失敗しました",
  },
  playMemory: {
    sectionTitle: "プレイメモ",
    system: "自動メモ",
    user: "ユーザーメモ",
    systemPlaceholder: "次のやり取りの完了後に自動生成されます。",
    userPlaceholder: "このセッションで維持したい設定や希望を入力",
    updatedAt: "更新: {{value}}",
    regenerate: "自動メモを再生成",
    regenerating: "自動メモを再生成中...",
    save: "ユーザーメモを保存",
    saving: "保存中...",
    error: "プレイメモの操作に失敗しました",
    updateWarning:
      "今回の結果は保存されましたが、自動メモを更新できませんでした。",
    manualOnlyNote:
      "NovelAI がすべての文章を作る構成では、自動メモは手番ごとには更新されません。「自動メモを再生成」を押すと、最初のやり取りから30件ぶんを取り込みます。",
    continue: "続きを取り込む（残り{{count}}件）",
    continueNote:
      "1回押すごとに、次の30件ぶんをいまの自動メモへ足します。「自動メモを再生成」は最初から作り直します。",
  },
  live2d: {
    sectionTitle: "Live2D モデル",
    description:
      "案内役キャラ(セレナ)を Live2D で表示します。モデルはアプリに同梱していますが、描画に必要な Live2D Cubism Core は同梱していません。下の手順で配置すると、キャラチャットの「姿」から Live2D を選べるようになります。配置しない間は 2D 立ち絵で会話できます。",
    statusChecking: "確認中…",
    statusReady: "配置済み",
    statusMissing: "未配置",
    recheck: "配置状況を確認",
    guideTitle: "Live2D Cubism Core の配置手順",
    step1: "Live2D の公式サイトから Cubism SDK for Web をダウンロードします。",
    step2: "ダウンロードしたZIPから、次のファイルを取り出します。",
    step3: "取り出したファイルを、起動方法に合わせて次のフォルダへ置きます。",
    step3Single: "取り出したファイルを、次のフォルダへ置きます。",
    pathPackaged: "配布パッケージを使っている場合",
    pathDev: "ソースから起動している場合",
    step4: "アプリを再起動し、ブラウザを再読み込みします。",
    step5:
      "キャラチャットで「セレナと話す」を開き、「姿」から「Live2D」を選ぶと表示されます。",
    openDownload: "ダウンロードページをブラウザで開く",
    licenseNote:
      "Live2D Cubism Core は Live2D Proprietary Software License の配布物です。本アプリには同梱していないため、利用者ご自身で使用許諾に同意のうえ入手してください。",
    licenseLink: "Live2D Proprietary Software 使用許諾契約書",
  },
  avatar: {
    sectionTitle: "3Dモデル (VRM)",
    description:
      "TSFシナリオの対面会話モードで、攻略対象の代わりに表示する3Dモデルを登録します。対応形式はVRM（0.x / 1.0）だけです。FBXやPMXはUnity + UniVRMやBlenderのVRMアドオンでVRMに変換してから登録してください。モデルの利用条件は各配布元の規約に従ってください。",
    namingRule:
      "同じキャラクターの衣装差分は、まとめて登録できます。ファイル名が「キャラクター名_衣装_髪型Ver.vrm」の形なら、最初の「_」までをキャラクター名として自動で分類します（例: サクラ_水着_髪束ねたVer.vrm → キャラクター「サクラ」、差分「水着 髪束ねたVer」）。分類はあとから各モデルの「キャラクターを編集」で付け替えられます。同じキャラクターの差分が2つ以上あると、対面会話モードで着替えの場面に合わせてモデルが切り替わります。",
    dropZone: "ここにVRMファイルをドロップ、またはクリックして選択（複数可）",
    dropActive: "ドロップして登録",
    uploading: "{{name}} を登録しています…",
    uploadingProgress: "{{name}} を登録しています…（{{index}}/{{total}}）",
    uploadPartialFailure: "{{failed}}件の登録に失敗しました: {{names}}",
    empty: "登録済みの3Dモデルはありません。",
    ungrouped: "キャラクター未設定",
    variantCount: "{{total}}種の差分",
    summary: "登録 {{total}}件・キャラクター {{characters}}",
    summaryEmpty: "登録済みのモデルはありません",
    showVariants: "差分を表示",
    hideVariants: "差分を隠す",
    autoClassify: "ファイル名から自動分類",
    autoClassifyHint:
      "モデル名（登録時のファイル名。VRMに名前が埋め込まれている場合はその名前）が「キャラクター名_衣装_髪型Ver」の形のモデルのうち、キャラクター未設定のものと差分の説明が空のものだけを分類します。設定済みの分類は変えません。",
    autoClassifyDone: "{{total}}件を分類しました。",
    autoClassifyNone: "ファイル名から分類できるモデルはありませんでした。",
    characterGroupHint:
      "対面会話モードでは、着替えの場面に合わせてこの中からモデルが切り替わります。",
    renameCharacter: "キャラクター名を変更",
    renameCharacterPrompt:
      "新しいキャラクター名（この{{total}}件すべてに適用）",
    editCharacter: "キャラクターを編集",
    modelName: "モデル名",
    characterName: "キャラクター名",
    characterNamePlaceholder: "空欄で未設定にする",
    variantLabel: "差分の説明",
    variantLabelPlaceholder: "例: 水着 髪束ねたVer",
    variantLabelHint:
      "着替え先を選ぶときの手掛かりになります。衣装と髪型が分かる短い言葉にしてください。",
    save: "保存",
    cancel: "キャンセル",
    author: "作者",
    license: "ライセンス",
    size: "サイズ",
    registeredAt: "登録日",
    spec0: "VRM 0.x",
    spec1: "VRM 1.0",
    preview: "プレビュー",
    rename: "名前を変更",
    renamePrompt: "新しい名前",
    delete: "削除",
    deleteConfirm:
      "「{{name}}」を削除しますか？このモデルを使っているシナリオは立ち絵に戻ります。",
    limit: "1ファイル {{size}} MiB まで",
    errors: {
      notVrm:
        "VRMファイルではありません。VRM形式（.vrm）に変換してから登録してください。",
      tooLarge: "ファイルが大きすぎます。",
      failed: "登録に失敗しました。",
      loadFailed: "一覧を取得できませんでした。",
    },
    previewTitle: "3Dモデルのプレビュー",
    previewExpression: "表情",
    previewGesture: "身振り",
    previewPlay: "身振りを再生",
    previewHint:
      "読み上げが無いので口は動きません。表情と身振りの見え方だけを確認できます。",
    close: "閉じる",
    expressions: {
      neutral: "ふつう",
      happy: "うれしい",
      sad: "かなしい",
      angry: "おこる",
      surprised: "おどろき",
      relaxed: "リラックス",
    },
    gestures: {
      idle: "なし",
      nod: "うなずく",
      shake_head: "首を振る",
      tilt_head: "首をかしげる",
      lean_forward: "前のめり",
      lean_back: "のけぞる",
      look_away: "目をそらす",
      bounce: "はずむ",
      bow: "おじぎ",
      look_down: "うつむく",
      perk_up: "はっとする",
      shrink: "ちぢこまる",
      sway: "ゆらゆらする",
      double_bounce: "おおはしゃぎ",
      wave_hand: "手を振る",
      raise_hand: "手をあげる",
      reach_out: "手をのばす",
      cheer: "ばんざい",
    },
  },
  speech: {
    sectionTitle: "音声合成 (AivisSpeech)",
    section1Title: "1. エンジンの設定",
    section2Title: "2. モデルのダウンロード",
    section3Title: "3. スピーカーとスタイルの設定",
    quickStartTitle: "クイックスタート（推奨）",
    quickStartStep1:
      "配置先を確認し、必要なら『AivisSpeech配置先ディレクトリ』を変更します（既定: プロジェクト直下の contrib/AivisSpeech）。",
    quickStartStep2:
      "『エンジン準備を一括実行』でダウンロード〜起動まで実行します。",
    quickStartStep3:
      "続けてモデルをダウンロードし、インストールしてからスピーカー一覧を取得します。",
    quickStartStep4:
      "最後にスピーカー/スタイルを選ぶと、ゲーム中のキャラ応答で音声再生とダウンロードが使えます。",
    prepareEngine: "エンジン準備を一括実行",
    runEnginePreparation: "エンジン準備を実行する",
    refreshStatus: "状態を更新",
    stopEngine: "エンジンを停止",
    showAdvanced: "高度な設定を表示",
    hideAdvanced: "高度な設定を隠す",
    openModelUrl: "モデルページをブラウザで開く",
    enable: "Text-To-Speechを有効にする",
    enableDesc:
      "有効時、ゲーム中のキャラ応答に音声再生/ダウンロードボタンを表示します。",
    useGpu: "GPUを利用する",
    useGpuDesc: "既定はCPUです。GPU環境がある場合のみ有効化してください。",
    engineDir: "AivisSpeech配置先ディレクトリ",
    enginePort: "エンジンのポート番号",
    enginePortDesc:
      "音声合成エンジンの待ち受けポートです。既定は {{port}} です。このポートが他のソフトで使用済みの場合に変更してください。変更するとスピーカーとスタイルの選択は解除されます。",
    enginePortInvalid: "ポート番号は 1〜65535 の整数で指定してください。",
    engineEndpoint: "接続先: {{url}}",
    externalEngineTitle: "VOICEVOX互換のエンジンに接続中",
    externalEngineDesc:
      "このポートでは、VOICEVOX互換のエンジンが動いています。AivisSpeech ではないため、エンジンのダウンロード/起動と音声合成モデル (.aivmx) のインストールは行えません。エンジンの起動と管理は、VOICEVOX互換のエンジン側で行ってください。",
    externalEngineTerms:
      "接続先エンジンおよび音声ライブラリの利用規約の順守は利用者の責任となります。本アプリは特定の外部エンジンへの対応を保証するものではありません。",
    actionChangeEnginePort: "ポート番号を変更中",
    modelDir: "モデル配置先ディレクトリ",
    engineUrl: "AivisSpeech ダウンロードURL",
    modelUrl: "モデル ダウンロードURL",
    engineZipPath: "エンジンZIPパス",
    modelFilePath: "モデルファイルパス",
    downloadEngine: "エンジンをダウンロード",
    extractEngine: "ZIPを展開",
    startEngine: "エンジンを起動",
    restartEngine: "エンジンを再起動",
    gpuRestartHint:
      "CPU/GPU設定を変えました。変更を反映するにはエンジンの再起動が必要です。",
    gpuNextStartHint:
      "CPU/GPU設定を変更しました。次回のエンジン起動時に反映されます。",
    downloadModel: "モデルをダウンロード",
    installModel: "モデルをインストール",
    fetchSpeakers: "スピーカー一覧を取得",
    speaker: "スピーカー",
    style: "スタイル",
    outputFormat: "音声形式",
    notSelected: "未選択",
    status: "状態",
    statusFailed: "状態取得失敗",
    statusReady: "利用可能",
    statusBusy: "処理中...",
    statusError: "エラーが発生しました",
    statusIdle: "エンジン未起動",
    statusIdleDesc: "『準備を実行』でエンジンを起動してください",
    processing: "処理中...",
    engineControlsLabel: "エンジンの操作",
    detailsSummary: "詳細情報（技術情報）",
    currentActionLabel: "現在の操作",
    setupStageLabel: "進捗ステージ",
    engineProcessLabel: "エンジンプロセス",
    engineHttpLabel: "エンジンHTTP",
    enginePidLabel: "PID",
    engineManagedLabel: "管理方式",
    engineManagedYes: "アプリ管理",
    engineManagedNo: "外部起動",
    actionIdle: "待機中",
    actionFailed: "失敗",
    actionDownloadEngine: "エンジンをダウンロード中",
    actionExtractEngine: "ZIPを展開中",
    actionStartEngine: "エンジンを起動中",
    actionRestartEngine: "エンジンを再起動中",
    actionStopEngine: "エンジンを停止中",
    actionDownloadModel: "モデルをダウンロード中",
    actionInstallModel: "モデルをインストール中",
    actionFetchSpeakers: "スピーカー一覧を取得中",
    stage: {
      initial: "未開始",
      engine_downloaded: "エンジンダウンロード完了",
      engine_extracted: "エンジン展開完了",
      engine_started: "エンジン起動完了",
      model_downloaded: "モデルダウンロード完了",
      model_installed: "モデルインストール完了",
      speakers_ready: "スピーカー選択可能",
    },
    engineDownloaded: "エンジンZIPを保存しました: {{path}}",
    engineExtracted: "エンジンを展開しました: {{runExe}}",
    engineStarted: "エンジン起動: {{status}} (pid: {{pid}})",
    engineAlreadyReady:
      "エンジンは既に起動済み、または利用可能です。準備をスキップしました。",
    engineRestarted: "エンジン再起動: {{status}} (pid: {{pid}})",
    engineStopped: "エンジン停止: {{status}} (pid: {{pid}})",
    preparingStep: "エンジン準備中 {{step}}/{{total}}...",
    prepareDone: "エンジン準備が完了しました (pid: {{pid}} / zip: {{path}})",
    modelDownloaded: "モデルを保存しました: {{path}}",
    modelInstalled: "モデルをインストールしました",
    speakersFetched: "スピーカーを取得しました ({{count}}件)",
    engineZipRequired: "先にエンジンZIPパスを指定してください",
    modelPathRequired: "先にモデルファイルパスを指定してください",
    modelGuideOpened: "モデル配置手順の案内を表示しました",
    modelGuideTitle: "モデル手動ダウンロードの案内",
    modelGuideIntro: "モデルを次のURLからダウンロードします。",
    modelGuideTargetFile: "対象ファイル {{fileName}} について、",
    modelGuideFolderIntro:
      "エクスプローラーで以下を入力してフォルダを開いてください。",
    modelGuidePlaceFile: "このフォルダに {{fileName}} を配置してください。",
    modelPlacementHint: "モデルを該当の場所に配置してください（{{path}}）",
    modelGuideClosedReadyInstall:
      "{{fileName}} の配置後、モデルをインストールしてください",
    modelDownloadBlocked:
      "モデルの自動ダウンロードがブロックされました。Cloudflare経由の場合は『モデルページをブラウザで開く』で取得し、保存後にモデルファイルパスを指定してインストールしてください。",
    operationFailed: "操作に失敗しました: {{message}}",
    actionHealthCheck: "ヘルスチェック中",
    linuxNoticeTitle: "Linux環境での実行について",
    linuxManagedDesc:
      "Linux環境では、音声合成エンジンはDocker Composeで管理します。アプリからの自動起動・停止は行いません。下のコマンドでコンテナを起動してから、ヘルスチェックで接続を確認してください。",
    linuxHealthCheck: "ヘルスチェックを実行",
    linuxModelRestartHint:
      "モデルを配置した後、コンテナに反映させるには `{{command}}` で再起動してください。",
  },
};
