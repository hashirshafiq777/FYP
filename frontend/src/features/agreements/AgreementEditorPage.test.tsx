import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { setAccessToken } from "../../api/client";
import en from "../../i18n/en";
import { renderWithProviders } from "../../test/renderWithProviders";
import AgreementEditorPage from "./AgreementEditorPage";
import { jsonResponse, rendered, RENT_TEMPLATE, savedAgreement } from "./testData";

const REQUIRED = ["party_1_name", "party_2_name", "party_2_cnic", "monthly_rent"];

const CNIC_DOCUMENT = {
  id: "d1",
  title: "CNIC - Bilal Ahmed",
  status: "ready",
  language: "en",
  doc_type: "identity",
  error: null,
  filename: "cnic.jpg",
  content_type: "image/jpeg",
  size_bytes: 1,
  page_count: 1,
  char_count: 10,
  ocr_used: true,
  detected_kind: "cnic",
  summary: null,
  field_count: 3,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

function renderEditor(route: string) {
  return renderWithProviders(
    <Routes>
      <Route path="/agreements" element={<p>agreements list</p>} />
      <Route path="/agreements/new/:templateId" element={<AgreementEditorPage />} />
      <Route path="/agreements/:agreementId" element={<AgreementEditorPage />} />
    </Routes>,
    { route },
  );
}

interface Calls {
  previews: Record<string, string>[];
  autofill: unknown[];
  created: unknown[];
  updated: unknown[];
  exported: string[];
}

/** A small fake of the agreements API: previews echo the values back as text. */
function mockApi(options: { documents?: unknown[]; onUpdate?: (body: Record<string, unknown>) => Response } = {}) {
  const calls: Calls = { previews: [], autofill: [], created: [], updated: [], exported: [] };
  const spy = vi.fn(async (input: unknown, init?: RequestInit) => {
    const url = String(input);
    const body = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {};

    if (url.endsWith("/agreements/templates/rent_agreement")) return jsonResponse(200, RENT_TEMPLATE);
    if (url.includes("/documents?")) {
      return jsonResponse(200, { items: options.documents ?? [], total: (options.documents ?? []).length });
    }
    if (url.endsWith("/agreements/preview")) {
      const values = body.values as Record<string, string>;
      calls.previews.push(values);
      const errors: Record<string, string> =
        values.party_2_cnic && !/^\d{5}-\d{7}-\d$/.test(values.party_2_cnic) ? { party_2_cnic: "invalid_cnic" } : {};
      const missing = REQUIRED.filter((key) => !values[key] || key in errors);
      return jsonResponse(200, { rendered: rendered(values, missing), errors });
    }
    if (url.endsWith("/agreements/autofill")) {
      calls.autofill.push(body);
      return jsonResponse(200, {
        values: {
          party_2_name: { value: "Bilal Ahmed", document_id: "d1", document_title: "CNIC - Bilal Ahmed", method: "fields" },
          party_2_cnic: { value: "42201-2222222-3", document_id: "d1", document_title: "CNIC - Bilal Ahmed", method: "fields" },
        },
        text_search: "skipped",
      });
    }
    if (url.endsWith("/agreements") && init?.method === "POST") {
      calls.created.push(body);
      const values = body.values as Record<string, string>;
      return jsonResponse(201, savedAgreement({ values, rendered: rendered(values, []), title: "Rent Agreement - Ali Raza and Bilal Ahmed" }));
    }
    if (url.endsWith("/agreements/a1") && init?.method === "PUT") {
      calls.updated.push(body);
      if (options.onUpdate) return options.onUpdate(body);
      const values = (body.values as Record<string, string>) ?? savedAgreement().values;
      return jsonResponse(200, savedAgreement({ values, rendered: rendered(values, []), status: (body.status as "draft" | "final") ?? "draft" }));
    }
    if (url.endsWith("/agreements/a1") && init?.method === "DELETE") return new Response(null, { status: 204 });
    if (url.endsWith("/agreements/a1")) return jsonResponse(200, savedAgreement());
    if (url.includes("/agreements/a1/export")) {
      calls.exported.push(url);
      return new Response(new Blob(["%PDF-1.7"]), {
        status: 200,
        headers: { "Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="gulshan-house.pdf"' },
      });
    }
    return jsonResponse(404, { error: { code: "not_found", message: "Not found." } });
  });
  vi.stubGlobal("fetch", spy);
  return calls;
}

/** Spec tasks T9, T10, T11. */
describe("AgreementEditorPage", () => {
  it("builds the form from the template and previews as the user types (R2, R4)", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    const calls = mockApi();
    renderEditor("/agreements/new/rent_agreement");

    // Sections and fields come from the template; optional fields are marked.
    expect(await screen.findByLabelText("Landlord's full name")).toBeTruthy();
    expect(screen.getByText("Rent and deposit")).toBeTruthy();
    expect(screen.getByLabelText(/Security deposit/).closest(".field")?.textContent).toContain(
      en["agreements.editor.optional"],
    );
    expect(screen.getByText("Format: 12345-1234567-1")).toBeTruthy();

    // The empty preview shows blanks and says how many details are missing (R4.2).
    expect(await screen.findByText(/a monthly rent of __________/)).toBeTruthy();
    expect(screen.getByText("Required details still blank: 4. They show as a line in the text below.")).toBeTruthy();
    // Accepting, signing and finalising wait until the agreement has been saved.
    expect(screen.getByText(en["agreements.review.saveFirst"])).toBeTruthy();
    expect(screen.queryByRole("button", { name: en["agreements.editor.finalise"] })).toBeNull();

    await user.type(screen.getByLabelText("Landlord's full name"), "Ali Raza");
    expect(await screen.findByText(/made between Ali Raza \(the "Landlord"\)/)).toBeTruthy();

    // A badly formed CNIC is reported on its own field (R2.3).
    await user.type(screen.getByLabelText("CNIC number"), "123");
    expect(await screen.findByText(en["agreements.error.invalid_cnic"])).toBeTruthy();

    // Nothing was saved by typing: only previews were requested (R4.4).
    expect(calls.created).toEqual([]);
    // Typing is debounced: far fewer previews than keystrokes.
    expect(calls.previews.length).toBeLessThan(8);
  });

  it("fills the form from a chosen document, marks where values came from, and keeps what was typed (R3)", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    const calls = mockApi({ documents: [CNIC_DOCUMENT] });
    renderEditor("/agreements/new/rent_agreement");

    await user.type(await screen.findByLabelText("Landlord's full name"), "Ali Raza");
    await user.selectOptions(await screen.findByLabelText("Document of the Tenant"), "d1");
    await user.click(screen.getByRole("button", { name: en["agreements.autofill.run"] }));

    // The tenant's details arrive, each with its source note (R3.6).
    await waitFor(() =>
      expect((screen.getByLabelText("Tenant's full name") as HTMLInputElement).value).toBe("Bilal Ahmed"),
    );
    expect((screen.getByLabelText("CNIC number") as HTMLInputElement).value).toBe("42201-2222222-3");
    expect(screen.getAllByText("From: CNIC - Bilal Ahmed").length).toBe(2);
    expect(screen.getByText("Details filled in: 2. Please check each one.")).toBeTruthy();
    // The assistant was unavailable for the deeper search, and the page says so (R3.8).
    expect(screen.getByText(en["agreements.autofill.skipped"])).toBeTruthy();
    // What the user typed was sent along, so the server leaves it alone (R3.7).
    expect(calls.autofill[0]).toEqual({
      template_id: "rent_agreement",
      sources: [{ document_id: "d1", role: "party_2" }],
      values: { party_1_name: "Ali Raza" },
    });
    expect((screen.getByLabelText("Landlord's full name") as HTMLInputElement).value).toBe("Ali Raza");

    // Editing an auto-filled value makes it the user's own: its source note goes.
    await user.type(screen.getByLabelText("Tenant's full name"), " Khan");
    expect(screen.getAllByText("From: CNIC - Bilal Ahmed").length).toBe(1);
  });

  it("points to the Documents page when nothing has been uploaded", async () => {
    setAccessToken("token");
    mockApi();
    renderEditor("/agreements/new/rent_agreement");

    expect(await screen.findByText(en["agreements.autofill.noDocuments"])).toBeTruthy();
    expect(screen.getByRole("link", { name: en["agreements.autofill.upload"] }).getAttribute("href")).toBe(
      "/documents",
    );
  });

  it("saves a new agreement with its values and sources (R5.1, R5.4)", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    const calls = mockApi({ documents: [CNIC_DOCUMENT] });
    renderEditor("/agreements/new/rent_agreement");

    await user.type(await screen.findByLabelText("Landlord's full name"), "Ali Raza");
    await user.selectOptions(await screen.findByLabelText("Document of the Tenant"), "d1");
    await user.click(screen.getByRole("button", { name: en["agreements.autofill.run"] }));
    await waitFor(() =>
      expect((screen.getByLabelText("Tenant's full name") as HTMLInputElement).value).toBe("Bilal Ahmed"),
    );
    expect(screen.getByText(en["agreements.editor.unsaved"])).toBeTruthy();

    await user.click(screen.getByRole("button", { name: en["agreements.editor.save"] }));

    expect(await screen.findByText(en["agreements.editor.saved"])).toBeTruthy();
    expect(calls.created).toEqual([
      {
        template_id: "rent_agreement",
        title: "",
        values: { party_1_name: "Ali Raza", party_2_name: "Bilal Ahmed", party_2_cnic: "42201-2222222-3" },
        sources: {
          party_2_name: { document_id: "d1", document_title: "CNIC - Bilal Ahmed", method: "fields" },
          party_2_cnic: { document_id: "d1", document_title: "CNIC - Bilal Ahmed", method: "fields" },
        },
        accepted_risks: [],
      },
    ]);
  });

  it("opens a saved agreement, marks it final and downloads it (R5.1, R6.1)", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    const calls = mockApi();
    const createObjectURL = vi.fn(() => "blob:fake");
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() }));
    renderEditor("/agreements/a1");

    // Loaded with its saved values and text.
    expect(((await screen.findByLabelText("Landlord's full name")) as HTMLInputElement).value).toBe("Ali Raza");
    expect((screen.getByLabelText(en["agreements.editor.titleLabel"]) as HTMLInputElement).value).toBe(
      "Rent Agreement - Ali Raza and Bilal Ahmed",
    );
    expect(screen.getByText(en["agreements.editor.saved"])).toBeTruthy();

    // Complete, so it can be marked final.
    const finalise = screen.getByRole("button", { name: en["agreements.editor.finalise"] });
    await waitFor(() => expect((finalise as HTMLButtonElement).disabled).toBe(false));
    await user.click(finalise);
    expect(await screen.findByRole("button", { name: en["agreements.editor.reopen"] })).toBeTruthy();
    expect(calls.updated[0]).toMatchObject({ status: "final" });

    // Nothing unsaved: the download fetches the file straight away, with the token.
    await user.click(screen.getByRole("button", { name: en["agreements.editor.download.pdf"] }));
    await waitFor(() => expect(calls.exported).toHaveLength(1));
    expect(calls.exported[0]).toContain("/agreements/a1/export?format=pdf");
    await waitFor(() => expect(createObjectURL).toHaveBeenCalledTimes(1));
    expect(calls.updated).toHaveLength(1); // no extra save was needed
  });

  it("saves unsaved changes before downloading, so the file matches the screen (R6.2)", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    const calls = mockApi();
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: vi.fn(() => "blob:fake"), revokeObjectURL: vi.fn() }));
    renderEditor("/agreements/a1");

    const rent = (await screen.findByLabelText("Monthly rent (Rs.)")) as HTMLInputElement;
    await user.clear(rent);
    await user.type(rent, "50000");
    await user.click(screen.getByRole("button", { name: en["agreements.editor.download.docx"] }));

    await waitFor(() => expect(calls.exported).toHaveLength(1));
    expect(calls.updated).toHaveLength(1);
    expect((calls.updated[0] as { values: Record<string, string> }).values.monthly_rent).toBe("50000");
    expect(calls.exported[0]).toContain("format=docx");
  });

  it("explains a refused 'final' and asks before deleting", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    mockApi({
      onUpdate: () =>
        jsonResponse(422, { error: { code: "agreement_blocked_open_risks", message: "Not ready to be final." } }),
    });
    renderEditor("/agreements/a1");

    const finalise = await screen.findByRole("button", { name: en["agreements.editor.finalise"] });
    await waitFor(() => expect((finalise as HTMLButtonElement).disabled).toBe(false));
    await user.click(finalise);
    expect((await screen.findByRole("alert")).textContent).toContain(en["agreements.error.incomplete"]);

    // Delete needs a second, explicit click.
    await user.click(screen.getByRole("button", { name: en["documents.detail.delete"] }));
    expect(screen.queryByText("agreements list")).toBeNull();
    await user.click(screen.getByRole("button", { name: en["documents.detail.confirmDelete"] }));
    expect(await screen.findByText("agreements list")).toBeTruthy();
  });

  it("shows risks as the form changes and lets the protected party accept one (R10, R11)", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    const flag = {
      id: "stamp_duty_on_seller",
      severity: "medium",
      protects: "party_1",
      protects_label: "Landlord",
      protects_label_ur: "مالک مکان",
      status: "open",
      blocks: true,
      can_accept: true,
      title: "Stamp duty on the sale deed is put on the Seller",
      title_ur: "",
      detail: "Stamp duty is normally paid by the Purchaser.",
      detail_ur: "",
      advice: "Change it to the Purchaser.",
      advice_ur: "",
      basis: "Stamp Act 1899, section 29(c).",
      basis_ur: "",
      question: "Stamp duty kaun deta hai?",
      fields: ["monthly_rent"],
    };
    const previews: { accepted_risks: string[] }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: unknown, init?: RequestInit) => {
        const url = String(input);
        if (url.endsWith("/agreements/templates/rent_agreement")) return jsonResponse(200, RENT_TEMPLATE);
        if (url.includes("/documents?")) return jsonResponse(200, { items: [], total: 0 });
        if (url.endsWith("/agreements/preview")) {
          const body = JSON.parse(String(init?.body)) as { values: Record<string, string>; accepted_risks: string[] };
          previews.push(body);
          const accepted = body.accepted_risks.includes(flag.id);
          // The flag is raised only once a rent has been entered.
          const risks = body.values.monthly_rent ? [{ ...flag, status: accepted ? "accepted" : "open", blocks: !accepted }] : [];
          return jsonResponse(200, {
            rendered: { ...rendered(body.values, []), risks, risk_state: risks.length === 0 ? "clear" : accepted ? "accepted" : "open" },
            errors: {},
          });
        }
        return jsonResponse(404, {});
      }),
    );
    renderEditor("/agreements/new/rent_agreement");

    // Nothing risky yet: the panel says so, in green.
    expect(await screen.findByText(en["agreements.risk.clear"])).toBeTruthy();

    // The moment the term is entered, the flag appears with its reason, basis and advice.
    await user.type(await screen.findByLabelText("Monthly rent (Rs.)"), "45000");
    expect(await screen.findByText("Stamp duty on the sale deed is put on the Seller")).toBeTruthy();
    expect(screen.getByText("Risks to settle before this agreement can be final: 1")).toBeTruthy();
    expect(screen.getByText("Protects the Landlord")).toBeTruthy();
    expect(screen.getByText("Stamp Act 1899, section 29(c).")).toBeTruthy();
    // A ready question is handed to the chatbot.
    expect(screen.getByRole("link", { name: en["agreements.risk.ask"] }).getAttribute("href")).toBe("/chat");

    // The protected party accepts it knowingly: the next preview carries the acceptance.
    await user.click(screen.getByRole("checkbox", { name: /The Landlord understands this and accepts it/ }));
    expect(await screen.findByText("Accepted by the Landlord")).toBeTruthy();
    expect(await screen.findByText(en["agreements.risk.accepted"])).toBeTruthy();
    expect(previews[previews.length - 1].accepted_risks).toEqual(["stamp_duty_on_seller"]);
  });

  it("shows each party its own terms and records a consent tick (R12)", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    const agreement = savedAgreement({
      blockers: ["consent_party_1", "consent_party_2", "signature_party_1", "signature_party_2"],
      consents: { party_1: null, party_2: null },
      signatures: {},
    });
    agreement.rendered = {
      ...agreement.rendered,
      party_1_terms: ["Let the Premises to the Tenant for 11 months."],
      party_2_terms: ["Pay rent of Rs. 45,000 by day 5 of each month."],
      signatures: [
        { role: "party_1", label: "Landlord", name: "Ali Raza" },
        { role: "party_2", label: "Tenant", name: "Bilal Ahmed" },
        { role: "witness_1", label: "Witness of the Landlord", name: "" },
        { role: "witness_2", label: "Witness of the Tenant", name: "" },
      ],
    };
    const consents: unknown[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: unknown, init?: RequestInit) => {
        const url = String(input);
        if (url.endsWith("/agreements/templates/rent_agreement")) return jsonResponse(200, RENT_TEMPLATE);
        if (url.includes("/documents?")) return jsonResponse(200, { items: [], total: 0 });
        if (url.endsWith("/agreements/preview")) return jsonResponse(200, { rendered: agreement.rendered, errors: {} });
        if (url.endsWith("/agreements/a1/consent")) {
          consents.push(JSON.parse(String(init?.body)));
          return jsonResponse(200, {
            ...agreement,
            consents: { party_1: "2026-12-08T10:10:00Z", party_2: null },
            blockers: ["consent_party_2", "signature_party_1", "signature_party_2"],
          });
        }
        if (url.endsWith("/agreements/a1")) return jsonResponse(200, agreement);
        return jsonResponse(404, {});
      }),
    );
    renderEditor("/agreements/a1");

    // Two separate lists, one per party, each with its own tick box.
    expect(await screen.findByText("Terms of the Landlord")).toBeTruthy();
    expect(screen.getByText("Let the Premises to the Tenant for 11 months.")).toBeTruthy();
    expect(screen.getByText("Terms of the Tenant")).toBeTruthy();
    expect(screen.getByText("The Landlord must tick the box under their terms.")).toBeTruthy();
    // Four signing places: both parties and one witness for each.
    expect(screen.getByLabelText("Full name of the Witness of the Tenant")).toBeTruthy();
    // It cannot be finalised yet.
    expect(
      (screen.getByRole("button", { name: en["agreements.editor.finalise"] }) as HTMLButtonElement).disabled,
    ).toBe(true);

    await user.click(screen.getByRole("checkbox", { name: /I, the Landlord, have read these terms/ }));
    await waitFor(() => expect(consents).toEqual([{ party: "party_1", accepted: true }]));
    await waitFor(() => expect(screen.queryByText("The Landlord must tick the box under their terms.")).toBeNull());
    expect(screen.getByText("The Tenant must tick the box under their terms.")).toBeTruthy();
  });

  it("lets the assistant fill the form from an instruction and lists what it changed (R15)", async () => {
    setAccessToken("token");
    const user = userEvent.setup();
    const asked: unknown[] = [];
    mockApi();
    const base = globalThis.fetch;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: unknown, init?: RequestInit) => {
        if (String(input).endsWith("/agreements/assistant")) {
          asked.push(JSON.parse(String(init?.body)));
          return jsonResponse(200, {
            reply: "Tenant ka naam aur CNIC set kar diye hain.",
            changes: [
              { field: "party_2_name", label: "Tenant's full name", label_ur: "", value: "Bilal Ahmed", source: "assistant", document_id: null, document_title: null },
              { field: "party_2_cnic", label: "CNIC number", label_ur: "", value: "42201-2222222-3", source: "document", document_id: "d1", document_title: "CNIC - Bilal Ahmed" },
            ],
          });
        }
        return base(input as RequestInfo, init);
      }),
    );
    renderEditor("/agreements/new/rent_agreement");

    await user.type(await screen.findByLabelText(en["agreements.assistant.label"]), "tenant ka naam Bilal Ahmed hai");
    await user.click(screen.getByRole("button", { name: en["agreements.assistant.send"] }));

    expect(await screen.findByText("Tenant ka naam aur CNIC set kar diye hain.")).toBeTruthy();
    expect((screen.getByLabelText("Tenant's full name") as HTMLInputElement).value).toBe("Bilal Ahmed");
    expect((screen.getByLabelText("CNIC number") as HTMLInputElement).value).toBe("42201-2222222-3");
    // The value that came from a document says so, on the field and in the assistant's list.
    expect(screen.getAllByText("From: CNIC - Bilal Ahmed").length).toBe(2);
    expect(asked).toEqual([{ template_id: "rent_agreement", message: "tenant ka naam Bilal Ahmed hai", values: {} }]);
  });

  it("goes back to the list when the agreement does not exist", async () => {
    setAccessToken("token");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: unknown) =>
        String(input).includes("/documents?")
          ? jsonResponse(200, { items: [], total: 0 })
          : jsonResponse(404, { error: { code: "not_found", message: "Agreement not found." } }),
      ),
    );
    renderEditor("/agreements/gone");
    expect(await screen.findByText("agreements list")).toBeTruthy();
  });
});
