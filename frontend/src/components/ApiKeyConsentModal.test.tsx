import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../i18n";
import i18n from "../i18n";
import ApiKeyConsentModal from "./ApiKeyConsentModal";

beforeEach(async () => {
  await i18n.changeLanguage("ja");
});

afterEach(cleanup);

describe("ApiKeyConsentModal", () => {
  it("NovelAI で文章も生成する構成では、テキスト生成の用途を出す", () => {
    render(<ApiKeyConsentModal onConsent={vi.fn()} onDecline={vi.fn()} />);

    const dialog = screen.getByRole("dialog");
    expect(dialog.textContent).toContain("画像生成");
    expect(dialog.textContent).toContain("テキスト生成");
    expect(dialog.textContent).toContain("心境テキスト、会話");
  });

  it("文章を NanoGPT で生成する構成では、NovelAI のキーを絵にだけ使うと伝える", () => {
    render(
      <ApiKeyConsentModal
        scope="imageOnly"
        onConsent={vi.fn()}
        onDecline={vi.fn()}
      />,
    );

    const dialog = screen.getByRole("dialog");
    expect(dialog.textContent).toContain("画像生成");
    expect(dialog.textContent).toContain(
      "NovelAIのテキスト生成には使用しません",
    );
    expect(dialog.textContent).not.toContain("心境テキスト、会話");
  });
});
