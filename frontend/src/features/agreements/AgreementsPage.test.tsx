import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { setAccessToken } from "../../api/client";
import en from "../../i18n/en";
import { renderWithProviders } from "../../test/renderWithProviders";
import AgreementsPage from "./AgreementsPage";
import { jsonResponse, savedAgreement, TEMPLATES } from "./testData";

function renderPage() {
  return renderWithProviders(
    <Routes>
      <Route path="/agreements" element={<AgreementsPage />} />
    </Routes>,
    { route: "/agreements" },
  );
}

function summary(overrides: object) {
  const { values: _v, sources: _s, errors: _e, rendered: _r, ...rest } = savedAgreement();
  void _v;
  void _s;
  void _e;
  void _r;
  return { ...rest, ...overrides };
}

/** Spec task T8 (R1.1, R1.2, R5.2). */
describe("AgreementsPage", () => {
  it("offers the templates and shows an empty list", async () => {
    setAccessToken("token");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: unknown) => {
        const url = String(input);
        if (url.endsWith("/agreements/templates")) return jsonResponse(200, TEMPLATES);
        if (url.includes("/agreements?")) return jsonResponse(200, { items: [], total: 0 });
        return jsonResponse(404, {});
      }),
    );
    renderPage();

    const card = await screen.findByRole("link", { name: /Rent Agreement/ });
    expect(card.getAttribute("href")).toBe("/agreements/new/rent_agreement");
    expect(screen.getByText("For renting out a house, flat, portion or shop.")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Employment Contract/ })).toBeTruthy();
    expect(await screen.findByText(en["agreements.list.empty.title"])).toBeTruthy();
  });

  it("lists saved agreements with their status and what is still missing", async () => {
    setAccessToken("token");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: unknown) => {
        const url = String(input);
        if (url.endsWith("/agreements/templates")) return jsonResponse(200, TEMPLATES);
        if (url.includes("/agreements?")) {
          return jsonResponse(200, {
            items: [
              summary({ id: "a1", title: "Gulshan house", status: "final", missing_count: 0 }),
              summary({ id: "a2", title: "Shop lease", status: "draft", missing_count: 3 }),
            ],
            total: 2,
          });
        }
        return jsonResponse(404, {});
      }),
    );
    renderPage();

    const finalRow = await screen.findByRole("link", { name: /Gulshan house/ });
    expect(finalRow.getAttribute("href")).toBe("/agreements/a1");
    expect(finalRow.textContent).toContain(en["agreements.status.final"]);

    const draftRow = screen.getByRole("link", { name: /Shop lease/ });
    expect(draftRow.textContent).toContain(en["agreements.status.draft"]);
    expect(draftRow.textContent).toContain("Details missing: 3");
  });

  it("still shows the templates when the saved list cannot be loaded", async () => {
    setAccessToken("token");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: unknown) => {
        const url = String(input);
        if (url.endsWith("/agreements/templates")) return jsonResponse(200, TEMPLATES);
        return jsonResponse(500, { error: { code: "internal_error", message: "boom" } });
      }),
    );
    renderPage();

    expect(await screen.findByRole("link", { name: /Rent Agreement/ })).toBeTruthy();
    expect((await screen.findByRole("alert")).textContent).toContain(en["error.server"]);
  });
});
