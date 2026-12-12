import type { AdventurePreset } from "../apis/adventure";

/**
 * TSFシナリオの 1 回の操作(手番・開幕)で生成される画像の最大枚数。
 *
 * 場面が変わらない手番は絵を描かず、romance の背景は現在地・時間帯が変わったときに
 * だけ描くので、実際の枚数はこれより少ないことがある。まとめて生成する前の確認
 * (NanoGPT)に「最大 N 枚」として出す。
 * 内訳は backend/gateway/services/adventure_service.py の手番・開幕の画像工程に合わせる。
 */
export function estimateAdventureImageMax(params: {
  kind: "turn" | "opening";
  preset: AdventurePreset;
  enableCompositeScene: boolean;
  /** この手番で主人公の立ち絵を描くか(毎ターン生成の設定) */
  drawPortrait: boolean;
  /** この手番で攻略対象の立ち絵を描くか(romance のみ効く) */
  drawPartner: boolean;
  /** 対面会話モード(romance のみ)。主人公の立ち絵と合成シーンを描かない */
  companionMode: boolean;
}): number {
  const {
    kind,
    preset,
    enableCompositeScene,
    drawPortrait,
    drawPartner,
    companionMode,
  } = params;
  const romance = preset === "romance";
  const composite = enableCompositeScene && !(romance && companionMode) ? 1 : 0;
  if (kind === "opening") {
    // 開幕は設定に関わらず、背景・主人公の立ち絵(romance は攻略対象も)を用意する
    return 2 + (romance ? 1 : 0) + composite;
  }
  const portrait = drawPortrait && !(romance && companionMode) ? 1 : 0;
  const partner = romance && drawPartner ? 1 : 0;
  // romance は現在地・時間帯が変わった手番で背景も描く
  const background = romance ? 1 : 0;
  return portrait + partner + composite + background;
}
