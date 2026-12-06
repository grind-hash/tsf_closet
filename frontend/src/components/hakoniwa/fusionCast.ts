import {
  HAKONIWA_FUSION_SOURCES_MAX,
  type HakoniwaResident,
} from "../../apis/hakoniwa";

/** 融合に混ざる、元の住民の1人ぶん(割合は合計 100 にそろえる前の値のことがある) */
export interface FusionSourcePreview {
  id: string;
  name: string;
  weight: number;
  /** 融合した日(その時点の姿を控えている)。これから融合する住民は今日 */
  fusedDay: number;
}

export interface FusionOutcome {
  /** 名前を引き継ぐ住民(割合が最大。同率なら並びの先 = 中心の住民) */
  mainId: string;
  name: string;
  /** 残る元の姿(割合は合計 100) */
  kept: FusionSourcePreview[];
  /** 上限を超えて失われる元の姿(元に戻しても戻らない) */
  lost: FusionSourcePreview[];
}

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
 * 融合の結果の見通し(名前・残る元の姿・失われる元の姿)。
 * members は中心の住民を先頭にした、融合する住民。すでに融合している住民は、控えている
 * 元の住民へ開く(割合は掛け合わせる)。元の姿が上限を超えたら、融合した日が古い順
 * (同じ日なら割合が小さい順)に失われる。バックエンドの fusion_outcome と同じ決め方
 */
export function fusionOutcome(
  members: HakoniwaResident[],
  shares: Record<string, number>,
  day: number,
): FusionOutcome {
  const main = members.reduce((best, member) =>
    (shares[member.id] ?? 0) > (shares[best.id] ?? 0) ? member : best,
  );
  const flat: FusionSourcePreview[] = members.flatMap((member) => {
    const share = shares[member.id] ?? 0;
    const sources = member.fusion?.sources ?? [];
    if (sources.length === 0) {
      return [
        { id: member.id, name: member.name, weight: share, fusedDay: day },
      ];
    }
    return sources.map((source) => ({
      id: source.id,
      name: source.name,
      weight: (share * source.weight) / 100,
      fusedDay: source.fused_day,
    }));
  });
  const overflow = flat.length - HAKONIWA_FUSION_SOURCES_MAX;
  const dropped = new Set(
    overflow > 0
      ? flat
          .map((item, index) => ({ item, index }))
          .sort(
            (a, b) =>
              a.item.fusedDay - b.item.fusedDay ||
              a.item.weight - b.item.weight ||
              a.index - b.index,
          )
          .slice(0, overflow)
          .map((entry) => entry.index)
      : [],
  );
  const kept = flat.filter((_, index) => !dropped.has(index));
  const keptShares = splitPercent(kept.map((item) => item.weight));
  return {
    mainId: main.id,
    name: main.name,
    kept: kept.map((item, index) => ({ ...item, weight: keptShares[index] })),
    lost: flat.filter((_, index) => dropped.has(index)),
  };
}
