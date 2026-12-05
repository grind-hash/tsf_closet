/**
 * 画像を 1 クリック 1 枚で描くか(NovelAI のとき)。
 *
 * NovelAI は生成ごとに、その生成を意図した人の操作を求める(スクリプト・ループ・
 * まとめて生成・AI の判断による代理生成は認めない)。NovelAI 利用時は自動生成や
 * まとめて生成をせず、「描く」ボタンを押したときだけ 1 枚描く。
 * 設定画面で「NovelAI でも以前の動きを使う」を ON にしているときは false。
 * バックエンドの providers.image_generation_needs_click と同じ判定。
 */
export function imageGenerationNeedsClick(settings: {
  imageProvider: string;
  novelaiAutoGeneration: boolean;
}): boolean {
  return (
    settings.imageProvider === "novelai" && !settings.novelaiAutoGeneration
  );
}

/**
 * 絵を描く操作を 1 クリック 1 枚にするか。
 *
 * 画像が NovelAI のとき(imageGenerationNeedsClick)に加えて、絵のためのタグづくりが
 * NovelAI の文章の制限に当たるとき(補助の生成も NovelAI へ向かう構成)も 1 枚ずつにする。
 * 画像が NovelAI 以外でも、絵を続けて描くとタグづくりが続けて NovelAI へ送られるため。
 * バックエンドの providers.drawing_needs_click と同じ判定。
 */
export function drawingNeedsClick(settings: {
  imageProvider: string;
  novelaiAutoGeneration: boolean;
  novelaiAuxTextLimited: boolean;
}): boolean {
  return imageGenerationNeedsClick(settings) || settings.novelaiAuxTextLimited;
}
