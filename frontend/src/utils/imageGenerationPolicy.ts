/**
 * 画像を 1 クリック 1 枚で描くか(NovelAI のとき)。
 *
 * NovelAI は生成ごとに、その生成を意図した人の操作を求める(スクリプト・ループ・
 * まとめて生成・AI の判断による代理生成は認めない)。NovelAI 利用時は自動生成や
 * まとめて生成をせず、「描く」ボタンを押したときだけ 1 枚描く。
 * 設定画面で「NovelAI でも以前の描き方を使う」を ON にしているときは false。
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
