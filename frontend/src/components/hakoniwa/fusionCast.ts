import type { HakoniwaResident } from "../../apis/hakoniwa";

/** スライダーで選べる割合の範囲(バックエンドは 1〜100 を受け、合計 100 にそろえ直す) */
export const FUSION_WEIGHT_MIN = 10;
export const FUSION_WEIGHT_MAX = 100;
export const FUSION_WEIGHT_STEP = 10;
export const FUSION_WEIGHT_DEFAULT = 50;

/**
 * 比を、合計 100 の整数(どれも 1 以上)に直す。
 * バックエンド(hakoniwa_fusion._split_percent)と同じ決め方にして、画面の表示と結果をそろえる
 */
export function splitPercent(raw: number[]): number[] {
  if (raw.length === 0) return [];
  let values = raw;
  let total = values.reduce((sum, value) => sum + value, 0);
  if (total <= 0) {
    values = raw.map(() => 1);
    total = values.length;
  }
  const exact = values.map((value) => (value * 100) / total);
  const shares = exact.map((value) => Math.max(1, Math.floor(value)));
  const order = exact
    .map((value, index) => ({ index, rest: value - Math.floor(value) }))
    .sort((a, b) => b.rest - a.rest)
    .map((item) => item.index);
  const sum = () => shares.reduce((acc, value) => acc + value, 0);
  for (let step = 0; sum() < 100; step += 1) {
    shares[order[step % order.length]] += 1;
  }
  while (sum() > 100) {
    shares[shares.indexOf(Math.max(...shares))] -= 1;
  }
  return shares;
}

/** 融合する住民の割合 {住民 id: %}。weights が null なら均等 */
export function fusionShares(
  memberIds: string[],
  weights: Record<string, number> | null,
): Record<string, number> {
  const raw = memberIds.map((id) =>
    weights ? (weights[id] ?? FUSION_WEIGHT_DEFAULT) : 1,
  );
  const shares = splitPercent(raw);
  return Object.fromEntries(memberIds.map((id, index) => [id, shares[index]]));
}

/**
 * 名前を引き継ぐ住民(割合が最大。同率なら並びの先 = 中心の住民)。
 * members は中心の住民を先頭にした、融合する住民。バックエンドの main_member_id と同じ決め方
 */
export function fusionMainMember(
  members: HakoniwaResident[],
  shares: Record<string, number>,
): HakoniwaResident {
  return members.reduce((best, member) =>
    (shares[member.id] ?? 0) > (shares[best.id] ?? 0) ? member : best,
  );
}

/**
 * 住民の頭数。融合した住民は、控えている元の住民の人数で数える
 * (融合を解くと全員が戻るので、人数の上限はこの数で見る。バックエンドの head_count と同じ)
 */
export function headCount(residents: HakoniwaResident[]): number {
  return residents.reduce(
    (sum, resident) => sum + Math.max(1, resident.fusion?.sources.length ?? 0),
    0,
  );
}
