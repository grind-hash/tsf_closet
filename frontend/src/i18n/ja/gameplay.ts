export const gameplay = {
  apiCost: "API Cost",
  resetCost: "コストをリセット",
  maskConfigured: "✓ マスクが設定されています",
  chatFetchFailed: "(応答の取得に失敗しました)",
  chatNetworkError: "(通信エラーが発生しました)",
  textFilteredTitle: "文章が途中で止まりました",
  textErrorTitle: "本文を生成できませんでした",
  imageAlt: "キャラクター画像",
  anlasTitle: "Anlas 追加消費の確認",
  anlasCancel: "キャンセル",
  anlasDoNotShowAgain: "ブラウザを閉じるまで表示しない",
  anlasPreciseReferenceBody:
    "精密参照画像の使用により追加で <strong>{{cost}} Anlas</strong> を消費します。続行しますか？",
  preciseRefDropTitle: "ドロップして精密参照画像に追加",
  preciseRefDropHint: "PNG / JPEG / WebP・10MBまで・最大6枚",
  preciseRefDropResultTitle: "精密参照画像の追加",
  novelaiUsageLabel: "V5上限",
  novelaiUsageExhausted: "上限到達",
  novelaiUsageTooltip: "NAI Diffusion V5 の残り生成量: {{percent}}%",
  v5UsageExhaustedBody:
    "NAI Diffusion V5 の利用上限を使い切っています。このまま生成するとAnlasを消費します。続行しますか？",
  deleteMessageTitle: "メッセージを削除",
  deleteMessageConfirm: "このメッセージと対応する応答を削除しますか？",
  deleteMessageResponsePreview: "削除される応答: {{preview}}",
  deleteMessageAction: "削除する",
  deleteMessageCancel: "キャンセル",
  deleteMessageError: "メッセージの削除に失敗しました",
  editMessageTitle: "修正して再生成",
  editMessageConfirm:
    "最新のメッセージを取り消し、入力欄に戻して修正できるようにしますか？（最新の画像は削除されます）",
  editMessageAction: "取り消して修正する",
  editMessageCancel: "キャンセル",
  anlasProceed: "続行",
  providerStatus: {
    label: "いまの構成と利用状況",
    hint: "文章と絵をどのプロバイダーで作るかは、設定ファイル（config.env）で決まります。",
    roleSeparator: "・",
    roles: {
      text: "文章",
      aux: "補助",
      image: "絵",
    },
    names: {
      novelai: "NovelAI",
      nanogpt: "NanoGPT",
      openrouter: "OpenRouter",
      selfhost: "セルフホスト",
      lmstudio: "LM Studio",
    },
  },
  nanogptUsageLabel: "NanoGPT の利用状況",
  nanogptLoading: "利用状況を読み込み中…",
  nanogptTokens: "入力 {{used}} / {{limit}}（今週）",
  nanogptTokensTitle:
    "NanoGPT のサブスクリプションの、今週の入力トークンです。リセットは {{reset}} です。",
  nanogptImages: "画像 残り {{remaining}} 枚",
  nanogptImagesTitle:
    "今日の画像の残りです（1 日 {{limit}} 枚）。リセットは {{reset}} です。",
  nanogptReference: "従量課金なら約 {{amount}}",
  nanogptReferenceTitle:
    "このブラウザで見てきた NanoGPT の生成を、従量課金の単価に換算した参考額です。サブスクリプションの枠の中なら、実際には請求されません。",
  nanogptCharged: "請求 {{amount}}",
  nanogptChargedTitle:
    "NanoGPT が実際に請求した額です。サブスクリプションの枠の中なら $0 です。",
  nanogptChargedPaygTitle:
    "このブラウザで見てきた NanoGPT の生成で、実際に請求された額です。従量課金のキーでは、文章は生成のたびに NanoGPT の残高から支払われます。",
  nanogptResetCost: "料金の表示を 0 に戻す",
  nanogptResetCostConfirmTitle: "料金の表示を 0 に戻しますか",
  nanogptResetCostConfirmBody:
    "従量課金に換算した参考額（{{reference}}）と、請求された額（{{charged}}）の表示を 0 に戻します。戻したあとは、元の数字に戻せません。",
  nanogptResetCostConfirmNote:
    "NanoGPT の枠の残りと、実際の請求は変わりません。",
  nanogptResetCostConfirmProceed: "0 に戻す",
  nanogptResetCostConfirmCancel: "やめる",
  nanogptNotConfigured:
    "NANOGPT_API_KEY が設定されていません。設定ファイルに書き足して、起動し直してください。",
  nanogptUnauthorized:
    "NanoGPT の API キーが受け付けられませんでした。設定ファイルの NANOGPT_API_KEY を確かめてください。",
  nanogptInactive:
    "NanoGPT のサブスクリプションが有効ではありません。NanoGPT の契約の状態を確かめてください。",
  nanogptUnavailable: "NanoGPT の利用状況を読めませんでした。",
  nanogptStale: "{{time}} 時点の数字です（読み直せませんでした）。",
  nanogptImagesExhausted:
    "今日の画像の枠を使い切りました（リセットは {{reset}}）。文章の生成は続けられます。",
  nanogptImagesExhaustedOverflow:
    "今日の画像の枠を使い切りました（リセットは {{reset}}）。この API キーでは、このあとの画像は残高から支払われます。",
  nanogptTokensExhausted:
    "今週の入力トークンの枠を使い切りました（リセットは {{reset}}）。",
  nanogptTokensExhaustedOverflow:
    "今週の入力トークンの枠を使い切りました（リセットは {{reset}}）。この API キーでは、このあとの文章は残高から支払われます。",
  imageBatchTitle: "まとめて画像を生成します",
  imageBatchBody: "{{count}} 枚の画像を生成します。よろしいですか。",
  imageBatchBodyUpTo: "最大 {{count}} 枚の画像を生成します。よろしいですか。",
  imageBatchRemaining: "今日の残りは {{remaining}} 枚です。",
  imageBatchRemainingUnknown: "今日の残りの枚数を読めませんでした。",
  imageBatchRemainingUnknownOverflow:
    "今日の残りの枚数を読めませんでした。残りを超えた分は残高から支払われます。",
  imageBatchExceeds: "今日の残りを超えるため、途中から生成できなくなります。",
  imageBatchExceedsOverflow:
    "今日の残りを超えるため、超えた分は残高から支払われます。",
  imageBatchPaidFromBalance:
    "選んでいる画像モデルの絵は、今日の画像の枠を使わず、1 枚ごとに NanoGPT の残高から支払われます。",
  imageBatchProceed: "生成する",
  imageBatchCancel: "やめる",
  imageBatchDoNotShowAgain: "ブラウザを閉じるまで表示しない",
};
