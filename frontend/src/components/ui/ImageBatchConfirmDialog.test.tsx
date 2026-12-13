import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import ImageBatchConfirmDialog from "./ImageBatchConfirmDialog";

beforeEach(async () => {
  await i18n.changeLanguage("ja");
});

afterEach(cleanup);

function renderDialog(
  props: Partial<Parameters<typeof ImageBatchConfirmDialog>[0]> = {},
) {
  const onConfirm = vi.fn();
  const onCancel = vi.fn();
  render(
    <ImageBatchConfirmDialog
      open
      count={5}
      upTo={false}
      remaining={92}
      overflowToBalance={false}
      onConfirm={onConfirm}
      onCancel={onCancel}
      {...props}
    />,
  );
  return { onConfirm, onCancel };
}

describe("ImageBatchConfirmDialog", () => {
  it("生成する枚数と今日の残りを出し、表示しない設定を選んで続けられる", () => {
    const { onConfirm } = renderDialog();
    expect(
      screen.getByText("5 枚の画像を生成します。よろしいですか。"),
    ).toBeTruthy();
    expect(
      screen.getByTestId("image-batch-confirm-remaining").textContent,
    ).toBe("今日の残りは 92 枚です。");
    fireEvent.click(screen.getByLabelText("ブラウザを閉じるまで表示しない"));
    fireEvent.click(screen.getByRole("button", { name: "生成する" }));
    expect(onConfirm).toHaveBeenCalledWith(true);
  });

  it("枚数が幅でしか分からないときは最大の枚数として出す", () => {
    renderDialog({ count: 4, upTo: true });
    expect(
      screen.getByText("最大 4 枚の画像を生成します。よろしいですか。"),
    ).toBeTruthy();
  });

  it("残りを超えるときは注意を出し、表示しない設定は選ばせない", () => {
    renderDialog({ count: 5, remaining: 3 });
    expect(
      screen.getByText(/今日の残りを超えるため、途中から生成できなくなります/),
    ).toBeTruthy();
    expect(
      screen.queryByLabelText("ブラウザを閉じるまで表示しない"),
    ).toBeNull();
  });

  it("残高からも支払うキーでは、超えた分が残高から支払われると伝える", () => {
    renderDialog({ count: 5, remaining: 3, overflowToBalance: true });
    expect(screen.getByText(/超えた分は残高から支払われます/)).toBeTruthy();
  });

  it("残りが読めていないときはそう書き、表示しない設定は選ばせない", () => {
    const { onCancel } = renderDialog({ remaining: null });
    expect(
      screen.getByTestId("image-batch-confirm-remaining").textContent,
    ).toBe("今日の残りの枚数を読めませんでした。");
    expect(
      screen.queryByLabelText("ブラウザを閉じるまで表示しない"),
    ).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "やめる" }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("残りが読めず、残高からも支払うキーでは、超えた分の支払いも伝える", () => {
    renderDialog({ remaining: null, overflowToBalance: true });
    expect(
      screen.getByTestId("image-batch-confirm-remaining").textContent,
    ).toBe(
      "今日の残りの枚数を読めませんでした。残りを超えた分は残高から支払われます。",
    );
  });
  it("1 枚ごとに残高から支払う画像モデルでは、残りの代わりにそのことを出し、表示しない設定も選べる", () => {
    const { onConfirm } = renderDialog({
      count: 5,
      remaining: 0,
      overflowToBalance: true,
      paidFromBalance: true,
    });
    expect(
      screen.getByTestId("image-batch-confirm-remaining").textContent,
    ).toBe(
      "選んでいる画像モデルの絵は、今日の画像の枠を使わず、1 枚ごとに NanoGPT の残高から支払われます。",
    );
    expect(screen.queryByText(/今日の残り/)).toBeNull();
    fireEvent.click(screen.getByLabelText("ブラウザを閉じるまで表示しない"));
    fireEvent.click(screen.getByRole("button", { name: "生成する" }));
    expect(onConfirm).toHaveBeenCalledWith(true);
  });
});
