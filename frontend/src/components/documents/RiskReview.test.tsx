import { fireEvent, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { setAccessToken } from "../../api/client";
import type { DocumentDetail } from "../../api/documents";
import en from "../../i18n/en";
import ur from "../../i18n/ur";
import Documents from "../../pages/Documents";
import { renderWithProviders } from "../../test/renderWithProviders";
import RiskReview from "./RiskReview";

const LEASE: DocumentDetail = {
  id: "d9",
  title: "Rent Agreement - House 12",
  language: "en",
  doc_type: "agreement",
  status: "ready",
  error: null,
  filename: "lease.pdf",
  content_type: "application/pdf",
  size_bytes: 20_000,
  page_count: 2,
  char_count: 900,
  ocr_used: false,
  detected_kind: "rent_agreement",
  summary: "A rent agreement for a house in Karachi.",
  field_count: 0,
  risk_status: "done",
  risk_level: "high",
  risk_score: 45,
  risk_flag_count: 2,
  created_at: "2026-12-08T10:00:00Z",
  updated_at: "2026-12-08T10:00:05Z",
  pages: [{ page: 1, text: "RENT AGREEMENT ...", method: "text" }],
  fields: [],
  risk_summary_en: "This agreement is heavily one-sided.",
  risk_summary_ur: "یہ معاہدہ بہت یک طرفہ ہے۔",
  risk_truncated: false,
  risk_flags: [
    {
      category: "termination",
      severity: "high",
      page: 2,
      quote: "terminate this agreement at any time without notice",
      reason_en: "You can be asked to leave with no warning.",
      reason_ur: "آپ کو بغیر اطلاع کے مکان خالی کرنے کو کہا جا سکتا ہے۔",
      suggestion_en: "Ask for at least one month of notice.",
      suggestion_ur: "کم از کم ایک ماہ کے نوٹس کا مطالبہ کریں۔",
    },
    {
      category: "made_up_category",
      severity: "medium",
      page: 2,
      quote: "A late fee of Rs. 2,000 per day applies",
      reason_en: "A daily late fee adds up very quickly.",
      reason_ur: "",
      suggestion_en: "",
      suggestion_ur: "",
    },
  ],
};

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("RiskReview", () => {
  it("shows the score, the counts and each flag with the document's own words", () => {
    renderWithProviders(<RiskReview document={LEASE} busy={false} onReview={() => {}} />, {
      withAuth: false,
    });

    expect(screen.getByText("Risk score: 45 out of 100")).toBeTruthy();
    expect(screen.getByText(`${en["risk.high"]}: 1`)).toBeTruthy();
    expect(screen.getByText(`${en["risk.medium"]}: 1`)).toBeTruthy();
    expect(screen.getByText("This agreement is heavily one-sided.")).toBeTruthy();

    // Flag one: category, page, quote, reason, advice.
    expect(screen.getByText(en["documents.risk.category.termination"])).toBeTruthy();
    expect(screen.getByText("terminate this agreement at any time without notice")).toBeTruthy();
    expect(screen.getByText("You can be asked to leave with no warning.")).toBeTruthy();
    expect(screen.getByText("Ask for at least one month of notice.")).toBeTruthy();
    // Flag two: an unknown category falls back to "Other"; no empty advice line.
    expect(screen.getByText(en["documents.risk.category.other"])).toBeTruthy();
    expect(screen.getAllByText(en["documents.risk.advice"]).length).toBe(1);

    // The limits of the check are always stated.
    expect(screen.getByText(en["documents.risk.disclaimer"])).toBeTruthy();
  });

  it("uses the Urdu explanation in Urdu and falls back to English when there is none", () => {
    // The provider reads the stored language when it mounts.
    window.localStorage.setItem("ldr.language", "ur");
    renderWithProviders(<RiskReview document={LEASE} busy={false} onReview={() => {}} />, {
      withAuth: false,
    });

    expect(screen.getByText("آپ کو بغیر اطلاع کے مکان خالی کرنے کو کہا جا سکتا ہے۔")).toBeTruthy();
    expect(screen.getByText("یہ معاہدہ بہت یک طرفہ ہے۔")).toBeTruthy();
    expect(screen.getByText(ur["documents.risk.category.termination"])).toBeTruthy();
    // No Urdu reason was supplied for the second flag: English is shown rather than nothing.
    expect(screen.getAllByText("A daily late fee adds up very quickly.").length).toBeGreaterThan(0);
  });

  it("keeps 'not checked', 'failed' and 'nothing found' visibly different", () => {
    const onReview = vi.fn();
    const { unmount } = renderWithProviders(
      <RiskReview document={{ ...LEASE, risk_status: "skipped", risk_flags: [] }} busy={false} onReview={onReview} />,
      { withAuth: false },
    );
    expect(screen.getByText(en["documents.risk.notChecked"])).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: en["documents.risk.check"] }));
    expect(onReview).toHaveBeenCalledTimes(1);
    // An unchecked document makes no claim about safety, so no disclaimer about "this check".
    expect(screen.queryByText(en["documents.risk.disclaimer"])).toBeNull();
    unmount();

    const failed = renderWithProviders(
      <RiskReview document={{ ...LEASE, risk_status: "failed", risk_flags: [] }} busy={false} onReview={onReview} />,
      { withAuth: false },
    );
    expect(screen.getByRole("alert").textContent).toContain(en["documents.risk.failed"]);
    expect(screen.queryByText(en["documents.risk.none"])).toBeNull();
    failed.unmount();

    renderWithProviders(
      <RiskReview
        document={{ ...LEASE, risk_level: "none", risk_score: 0, risk_flags: [], risk_truncated: true }}
        busy={false}
        onReview={onReview}
      />,
      { withAuth: false },
    );
    expect(screen.getByText(en["documents.risk.none"])).toBeTruthy();
    expect(screen.getByText(en["documents.risk.truncated"])).toBeTruthy();
  });
});

describe("Documents page risk review", () => {
  it("runs a review on request and shows the result on the page and in the list", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    const unchecked = { ...LEASE, risk_status: "skipped", risk_level: "none", risk_score: 0, risk_flag_count: 0 };
    const { pages: _pages, fields: _fields, risk_flags: _flags, ...summary } = unchecked;
    void _pages;
    void _fields;
    void _flags;
    let reviewed = false;
    const spy = vi.fn(async (input: unknown, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/documents/d9/risk-review") && init?.method === "POST") {
        reviewed = true;
        return jsonResponse(200, LEASE);
      }
      if (url.includes("/documents?")) return jsonResponse(200, { items: [summary], total: 1 });
      if (url.endsWith("/documents/d9")) {
        return jsonResponse(200, reviewed ? LEASE : { ...unchecked, risk_flags: [] });
      }
      return jsonResponse(404, {});
    });
    vi.stubGlobal("fetch", spy);

    renderWithProviders(
      <Routes>
        <Route path="/documents/:documentId?" element={<Documents />} />
      </Routes>,
      { route: "/documents/d9" },
    );

    await user.click(await screen.findByRole("button", { name: en["documents.risk.check"] }));

    expect(await screen.findByText("Risk score: 45 out of 100")).toBeTruthy();
    expect(screen.getByText("terminate this agreement at any time without notice")).toBeTruthy();
    // The list entry now carries the level too.
    expect(screen.getByText(`Risk: ${en["risk.high"]}`)).toBeTruthy();
  });
});
