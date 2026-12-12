export const apiKeyConsent = {
  title: "APIキーの利用について",
  intro:
    "本アプリでは、config.envに設定されたNovelAI APIキーを以下の目的で利用します。よろしいですか？",
  usagePlanTitle: "プラン情報・残高の取得",
  usagePlanDesc:
    "Opusプランかどうかの判断、および現在のAnlas残高の表示に使用します",
  usageImageTitle: "画像生成",
  usageImageDesc: "キャラクターの変身画像を生成します",
  // 文章を NanoGPT で生成し、NovelAI では絵だけを描く構成
  usageImageOnlyDesc:
    "キャラクターの変身画像を生成します。文章はNanoGPTで生成するため、NovelAIのテキスト生成には使用しません",
  usageTextTitle: "テキスト生成",
  usageTextDesc:
    "心境テキスト、会話、自分自身モードのキャラ性格テキスト、画像用プロンプトを生成します",
  safety:
    "本アプリはOSSであり、ご自身のパソコン環境（localhost）でお楽しみいただくことを想定しています。APIキーがブラウザに保存されたり、本アプリから外部に送信されることはありません。",
  notice: "なお、一般的なセキュリティ対策として、",
  noticeStrong: "定期的にAPIキーをリセットすること",
  noticeEnd: "を推奨いたします。",
  decline: "キャンセル",
  consent: "同意して続行",
  // NovelAI と NanoGPT の同意をまとめて取るダイアログ
  combined: {
    intro:
      "本アプリでは、config.envに設定されたNovelAIとNanoGPTのAPIキーを、それぞれ以下の目的で利用します。よろしいですか？各キーの詳しい利用目的は、見出しを押すと開きます。",
    novelaiTitle: "NovelAI の API キーの利用目的",
    nanogptTitle: "NanoGPT の API キーの利用目的",
    summarySeparator: "、",
    safety:
      "本アプリはOSSであり、ご自身のパソコン環境（localhost）でお楽しみいただくことを想定しています。APIキーがブラウザに保存されたり、それぞれのサービス（NovelAI・NanoGPT）以外へ送信されたりすることはありません。",
  },
  // 前に同意した範囲より広く使う構成に変わったとき
  reconfirm:
    "前回の同意より広い用途でこのAPIキーを使う構成に変わったため、あらためて確認します。",
  // NanoGPT 版で出す文面。ここに無い項目(見出し・ボタンなど)は上の文面を共用する
  nanogpt: {
    intro:
      "本アプリでは、config.envに設定されたNanoGPT APIキーを以下の目的で利用します。よろしいですか？",
    usagePlanTitle: "利用状況の取得",
    usagePlanDesc:
      "サブスクリプションの残り（今週の入力トークン・今日の画像の枚数）と、キーの種類の表示に使用します",
    usageImageDesc:
      "キャラクターの変身画像や立ち絵を生成します。いまの絵を元に描き変えるときは、その絵をNanoGPTへ送ります",
    usageTextDesc:
      "心境テキスト、会話、物語、画像用プロンプトを生成します。画像用プロンプトを作るときに、いまの絵をNanoGPTへ送って読み取らせることがあります",
    usageTextOnlyDesc:
      "心境テキスト、会話、物語、画像用プロンプトを生成します。絵はNovelAIで生成します",
    // 補助の文章生成の送り先にだけ NanoGPT を選んでいる構成
    usageAuxOnlyDesc:
      "本文以外の補助の文章生成（計画・判定・画像用のタグへの変換・要約など）に使用します。物語・心境・返答などの本文と絵はNovelAIで生成しますが、要約や判定のために、それまでの会話や心境などの文章をNanoGPTへ送ることがあります（絵は送りません）",
    declineAux: "NovelAI のままに戻す",
    declineAuxNote:
      "「NovelAI のままに戻す」を選ぶと、設定「補助の文章生成」の送り先を「NovelAI のまま」に戻して続けます。",
    safety:
      "本アプリはOSSであり、ご自身のパソコン環境（localhost）でお楽しみいただくことを想定しています。APIキーがブラウザに保存されたり、NanoGPT以外へ送信されたりすることはありません。",
    subscriptionOnly:
      "APIキーの種類は「Subscription only」をおすすめします。枠を使い切っても、残高から支払われません。",
  },
};
