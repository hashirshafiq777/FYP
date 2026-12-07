/**
 * Agreement generator API. Mirrors `backend/app/agreements/schemas.py`.
 * Spec: `specs/agreement-generator/02-design.md`, section 5.
 */

import { request, requestFile } from "../../api/client";

export type FieldKind = "text" | "textarea" | "date" | "number" | "money" | "cnic";
export type AgreementStatus = "draft" | "final";
export type SourceRole = "party_1" | "party_2" | "general";
export type ExportFormat = "docx" | "pdf";

export interface TemplateSummary {
  id: string;
  title: string;
  title_ur: string;
  description: string;
  description_ur: string;
}

export interface TemplateSection {
  key: string;
  title: string;
  title_ur: string;
}

export interface TemplateField {
  key: string;
  label: string;
  label_ur: string;
  section: string;
  kind: FieldKind;
  required: boolean;
  party: "party_1" | "party_2" | null;
  hint: string;
  hint_ur: string;
}

export interface TemplateDetail extends TemplateSummary {
  party_1: string;
  party_1_ur: string;
  party_2: string;
  party_2_ur: string;
  sections: TemplateSection[];
  fields: TemplateField[];
}

export interface RenderedAgreement {
  title: string;
  preamble: string;
  clauses: { number: number; heading: string; text: string }[];
  closing: string;
  signatures: { role: string; name: string }[];
  notice: string;
  /** Required fields still empty; they appear as blanks in the text. */
  missing: string[];
}

/** Where an auto-filled value came from. */
export interface FieldSource {
  document_id: string;
  document_title: string;
  /** fields: read at upload. text: found by searching the document's text. */
  method: "fields" | "text";
}

export interface AutofillSuggestion extends FieldSource {
  value: string;
}

export interface AutofillResponse {
  values: Record<string, AutofillSuggestion>;
  text_search: "done" | "skipped" | "not_needed";
}

export interface PreviewResponse {
  rendered: RenderedAgreement;
  /** field key -> error code (`invalid_cnic`, `invalid_date`, `invalid_number`). */
  errors: Record<string, string>;
}

export interface AgreementSummary {
  id: string;
  template_id: string;
  template_title: string;
  template_title_ur: string;
  title: string;
  status: AgreementStatus;
  missing_count: number;
  created_at: string;
  updated_at: string;
}

export interface AgreementDetail extends AgreementSummary {
  values: Record<string, string>;
  sources: Record<string, FieldSource>;
  errors: Record<string, string>;
  rendered: RenderedAgreement;
}

export interface AgreementList {
  items: AgreementSummary[];
  total: number;
}

/** Auto-fill may search several documents' text with the language model. */
export const AUTOFILL_TIMEOUT_MS = 120_000;
const EXPORT_TIMEOUT_MS = 60_000;

const BASE = "/agreements";

export function listTemplates(signal?: AbortSignal): Promise<TemplateSummary[]> {
  return request<TemplateSummary[]>(`${BASE}/templates`, { auth: true, signal });
}

export function fetchTemplate(id: string, signal?: AbortSignal): Promise<TemplateDetail> {
  return request<TemplateDetail>(`${BASE}/templates/${encodeURIComponent(id)}`, { auth: true, signal });
}

export function previewAgreement(
  templateId: string,
  values: Record<string, string>,
  signal?: AbortSignal,
): Promise<PreviewResponse> {
  return request<PreviewResponse>(`${BASE}/preview`, {
    method: "POST",
    auth: true,
    body: { template_id: templateId, values },
    signal,
  });
}

export function autofillAgreement(
  templateId: string,
  sources: { document_id: string; role: SourceRole }[],
  values: Record<string, string>,
): Promise<AutofillResponse> {
  return request<AutofillResponse>(`${BASE}/autofill`, {
    method: "POST",
    auth: true,
    body: { template_id: templateId, sources, values },
    timeoutMs: AUTOFILL_TIMEOUT_MS,
  });
}

export function listAgreements(signal?: AbortSignal): Promise<AgreementList> {
  return request<AgreementList>(`${BASE}?limit=100`, { auth: true, signal });
}

export function fetchAgreement(id: string, signal?: AbortSignal): Promise<AgreementDetail> {
  return request<AgreementDetail>(`${BASE}/${encodeURIComponent(id)}`, { auth: true, signal });
}

export function createAgreement(payload: {
  template_id: string;
  title?: string;
  values: Record<string, string>;
  sources: Record<string, FieldSource>;
}): Promise<AgreementDetail> {
  return request<AgreementDetail>(BASE, { method: "POST", auth: true, body: payload });
}

export function updateAgreement(
  id: string,
  payload: {
    title?: string;
    values?: Record<string, string>;
    sources?: Record<string, FieldSource>;
    status?: AgreementStatus;
  },
): Promise<AgreementDetail> {
  return request<AgreementDetail>(`${BASE}/${encodeURIComponent(id)}`, {
    method: "PUT",
    auth: true,
    body: payload,
  });
}

export function deleteAgreement(id: string): Promise<void> {
  return request<void>(`${BASE}/${encodeURIComponent(id)}`, { method: "DELETE", auth: true });
}

/** Fetch the exported file and hand it to the browser as a download. */
export async function downloadAgreement(id: string, format: ExportFormat): Promise<void> {
  const { blob, filename } = await requestFile(
    `${BASE}/${encodeURIComponent(id)}/export?format=${format}`,
    { auth: true, timeoutMs: EXPORT_TIMEOUT_MS },
  );
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename ?? `agreement.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  // Give the browser a moment to start the download before the URL is released.
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
