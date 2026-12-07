import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { setAccessToken } from "../api/client";
import en from "../i18n/en";
import { renderWithProviders } from "../test/renderWithProviders";
import History from "./History";

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function mockLists(options: { failDocuments?: boolean; empty?: boolean } = {}) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: unknown) => {
      const url = String(input);
      if (options.empty) return json({ items: [], total: 0 });
      if (url.includes("/chat/conversations?")) {
        return json({ items: [{ id: "c1", title: "Notice period?", updated_at: "2026-12-08T09:00:00Z" }], total: 1 });
      }
      if (url.includes("/documents?")) {
        if (options.failDocuments) return json({ error: { code: "internal_error", message: "boom" } }, 500);
        return json({ items: [{ id: "d1", title: "Gulshan lease", created_at: "2026-12-08T11:00:00Z" }], total: 1 });
      }
      if (url.includes("/agreements?")) {
        return json({ items: [{ id: "a1", title: "Rent Agreement - Ali", updated_at: "2026-12-08T10:00:00Z" }], total: 1 });
      }
      return json({}, 404);
    }),
  );
}

describe("History page", () => {
  it("merges questions, documents and agreements, newest first, each linking to where it lives", async () => {
    setAccessToken("token");
    mockLists();
    renderWithProviders(<History />, { route: "/history" });

    const rows = await screen.findAllByRole("link");
    expect(rows.map((row) => row.getAttribute("href"))).toEqual(["/documents/d1", "/agreements/a1", "/chat/c1"]);
    expect(rows[0].textContent).toContain("Gulshan lease");
    expect(rows[0].textContent).toContain(en["history.kind.document"]);
    expect(rows[2].textContent).toContain(en["history.kind.conversation"]);
  });

  it("filters by kind and by search text", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    mockLists();
    renderWithProviders(<History />, { route: "/history" });
    await screen.findAllByRole("link");

    await user.click(screen.getByRole("button", { name: en["history.filter.agreements"] }));
    expect(screen.getAllByRole("link").map((row) => row.getAttribute("href"))).toEqual(["/agreements/a1"]);

    await user.click(screen.getByRole("button", { name: en["history.filter.all"] }));
    await user.type(screen.getByPlaceholderText(en["history.search"]), "gulshan");
    expect(screen.getAllByRole("link").map((row) => row.getAttribute("href"))).toEqual(["/documents/d1"]);

    await user.type(screen.getByPlaceholderText(en["history.search"]), "zzz");
    expect(screen.queryAllByRole("link")).toEqual([]);
    expect(screen.getByText(en["history.noMatch"])).toBeTruthy();
  });

  it("shows what it could load when one list fails, and says so", async () => {
    setAccessToken("token");
    mockLists({ failDocuments: true });
    renderWithProviders(<History />, { route: "/history" });

    const rows = await screen.findAllByRole("link");
    expect(rows.map((row) => row.getAttribute("href"))).toEqual(["/agreements/a1", "/chat/c1"]);
    expect(screen.getByRole("alert").textContent).toContain(en["history.partial"]);
  });

  it("explains an empty history", async () => {
    setAccessToken("token");
    mockLists({ empty: true });
    renderWithProviders(<History />, { route: "/history" });
    expect(await screen.findByText(en["history.empty.title"])).toBeTruthy();
  });
});
