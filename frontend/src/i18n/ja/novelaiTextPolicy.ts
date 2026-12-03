export const novelaiTextPolicy = {
  modes: {
    game: "通常プレイ",
    adventure: "TSFシナリオ",
    characterChat: "キャラチャット",
    salon: "サロン経営",
    hakoniwa: "箱庭",
  },
  title: "{{mode}}は、いまの設定では使えません",
  reason:
    "NovelAI の API 利用方針では、生成のたびに人が操作して始めることが求められています。{{mode}}は1回の操作の裏で NovelAI の文章生成を何回も行うため、いまの設定では止めています。",
  howToTitle: "使えるようにするには",
  howToAux:
    "設定画面の「補助の文章生成」で OpenRouter か自分のサーバーを選ぶ。本文以外の文章生成がそちらへ移り、NovelAI へ送る文章は1回の操作につき本文の1回だけになります（設定ファイル config.env に OPENROUTER_API_KEY か LITELLM_BASE_URL が必要です）。",
  howToAuxNotEnough:
    "{{mode}}は本文も1回の操作で何回も作るため、「補助の文章生成」の送り先を選ぶだけでは使えません。1回の操作で1回になるよう作り直す予定です。",
  howToPrevious:
    "設定画面の「NovelAI でも以前の動きを使う」を ON にする。以前のバージョンと同じ動きに戻りますが、この動きは方針に沿わないものを含むため、NovelAI のアカウントが利用停止などの対象になるおそれがあります。",
  openSettings: "設定を開く",
  memoryBlocked:
    "NovelAI の API 利用方針に合わせ、いまの設定では止めています（まとめて何回も文章を生成するため）。設定画面の「補助の文章生成」で OpenRouter か自分のサーバーを選ぶか、「NovelAI でも以前の動きを使う」を ON にすると使えます。",
};
