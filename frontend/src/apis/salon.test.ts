import { afterEach, describe, expect, it, vi } from "vitest";
import { requestSalonVisit, SalonRequestError } from "./salon";

function mockFetch(status: number, body: unknown) {
  const fetchMock = vi.fn(async () => ({
    ok: status >= 200 && status < 300,
    status,
    statusText: "",
    json: async () => body,
  }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("requestSalonVisit", () => {
  it("依頼を聞く API へ、言語と試す段階を送る", async () => {
    const result = { request: { wish: "願い" }, run: { id: "run-1" } };
    const fetchMock = mockFetch(200, result);

    await expect(
      requestSalonVisit("run-1", "visit-1", "ja", "self"),
    ).resolves.toEqual(result);

    const [url, init] = fetchMock.mock.calls[0] as unknown as [
      string,
      RequestInit,
    ];
    expect(url).toMatch(/\/salon\/runs\/run-1\/visits\/visit-1\/request$/);
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual({
      language: "ja",
      stage: "self",
    });
  });

  it("最初の操作では段階を指定しない", async () => {
    const fetchMock = mockFetch(200, {});
    await requestSalonVisit("run-1", "visit-1", "ja");

    const [, init] = fetchMock.mock.calls[0] as unknown as [
      string,
      RequestInit,
    ];
    expect(JSON.parse(String(init.body))).toEqual({
      language: "ja",
      stage: null,
    });
  });

  it("失敗の応答から、理由と次に試す段階を受け取る", async () => {
    mockFetch(400, {
      detail: {
        error: "request_failed",
        message: "依頼を受け取れませんでした",
        next_stage: "all_ages",
      },
    });

    const error = await requestSalonVisit("run-1", "visit-1", "ja").catch(
      (caught: unknown) => caught,
    );

    expect(error).toBeInstanceOf(SalonRequestError);
    expect((error as SalonRequestError).message).toBe(
      "依頼を受け取れませんでした",
    );
    expect((error as SalonRequestError).nextStage).toBe("all_ages");
  });

  it("段階の無い失敗と、知らない段階は null にする", async () => {
    mockFetch(400, {
      detail: { error: "not_serving", message: "接客中のお客様ではありません" },
    });
    const plain = await requestSalonVisit("run-1", "visit-1", "ja").catch(
      (caught: unknown) => caught,
    );
    expect((plain as SalonRequestError).nextStage).toBeNull();

    mockFetch(400, {
      detail: { error: "request_failed", message: "x", next_stage: "adult" },
    });
    const unknown = await requestSalonVisit("run-1", "visit-1", "ja").catch(
      (caught: unknown) => caught,
    );
    expect((unknown as SalonRequestError).nextStage).toBeNull();

    // 本文が JSON でない応答でも落とさない
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 502,
        statusText: "Bad Gateway",
        json: async () => {
          throw new Error("not json");
        },
      })),
    );
    const broken = await requestSalonVisit("run-1", "visit-1", "ja").catch(
      (caught: unknown) => caught,
    );
    expect((broken as SalonRequestError).message).toBe(
      "依頼を伺えませんでした",
    );
  });
});
