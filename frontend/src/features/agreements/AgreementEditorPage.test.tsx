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
    // An incomplete agreement cannot be marked final (R2.4).
    expect(
      (screen.getByRole("button", { name: en["agreements.editor.finalise"] }) as HTMLButtonElement).disabled,
    ).toBe(true);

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
        jsonResponse(422, { error: { code: "agreement_incomplete", message: "Fill every required field." } }),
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
