/** Shared fixtures for the agreement generator tests. Not imported by the application. */

import type { AgreementDetail, RenderedAgreement, TemplateDetail, TemplateSummary } from "./api";

export const TEMPLATES: TemplateSummary[] = [
  {
    id: "rent_agreement",
    title: "Rent Agreement",
    title_ur: "کرایہ نامہ",
    description: "For renting out a house, flat, portion or shop.",
    description_ur: "مکان، فلیٹ، پورشن یا دکان کرائے پر دینے کے لیے۔",
  },
  {
    id: "employment_contract",
    title: "Employment Contract",
    title_ur: "ملازمت کا معاہدہ",
    description: "For hiring an employee.",
    description_ur: "ملازم رکھنے کے لیے۔",
  },
];

/** A cut-down rent agreement: enough fields to exercise every field kind used in tests. */
export const RENT_TEMPLATE: TemplateDetail = {
  ...TEMPLATES[0],
  party_1: "Landlord",
  party_1_ur: "مالک مکان",
  party_2: "Tenant",
  party_2_ur: "کرایہ دار",
  sections: [
    { key: "party_1", title: "Landlord", title_ur: "مالک مکان" },
    { key: "party_2", title: "Tenant", title_ur: "کرایہ دار" },
    { key: "money", title: "Rent and deposit", title_ur: "کرایہ اور ڈپازٹ" },
  ],
  fields: [
    { key: "party_1_name", label: "Landlord's full name", label_ur: "مالک مکان کا پورا نام", section: "party_1", kind: "text", required: true, party: "party_1", hint: "", hint_ur: "" },
    { key: "party_2_name", label: "Tenant's full name", label_ur: "کرایہ دار کا پورا نام", section: "party_2", kind: "text", required: true, party: "party_2", hint: "", hint_ur: "" },
    { key: "party_2_cnic", label: "CNIC number", label_ur: "شناختی کارڈ نمبر", section: "party_2", kind: "cnic", required: true, party: "party_2", hint: "Format: 12345-1234567-1", hint_ur: "طریقہ: 12345-1234567-1" },
    { key: "monthly_rent", label: "Monthly rent (Rs.)", label_ur: "ماہانہ کرایہ (روپے)", section: "money", kind: "money", required: true, party: null, hint: "", hint_ur: "" },
    { key: "security_deposit", label: "Security deposit (Rs.)", label_ur: "سیکیورٹی ڈپازٹ (روپے)", section: "money", kind: "money", required: false, party: null, hint: "", hint_ur: "" },
  ],
};

export function rendered(values: Record<string, string>, missing: string[]): RenderedAgreement {
  const show = (key: string) => values[key] || "__________";
  return {
    title: "RENT AGREEMENT",
    preamble: `This Rent Agreement is made between ${show("party_1_name")} (the "Landlord") and ${show("party_2_name")} (the "Tenant").`,
    clauses: [
      { number: 1, heading: "Rent", text: `The Tenant shall pay a monthly rent of ${show("monthly_rent")}.` },
      { number: 2, heading: "Governing law and disputes", text: "This agreement is governed by the laws of Pakistan." },
    ],
    closing: "IN WITNESS WHEREOF, the parties have signed this agreement.",
    signatures: [
      { role: "Landlord", name: values.party_1_name ?? "" },
      { role: "Tenant", name: values.party_2_name ?? "" },
    ],
    notice: "This document is a draft. It is not legal advice.",
    missing,
  };
}

export function savedAgreement(overrides: Partial<AgreementDetail> = {}): AgreementDetail {
  const values = { party_1_name: "Ali Raza", party_2_name: "Bilal Ahmed", party_2_cnic: "42201-2222222-3", monthly_rent: "45000" };
  return {
    id: "a1",
    template_id: "rent_agreement",
    template_title: "Rent Agreement",
    template_title_ur: "کرایہ نامہ",
    title: "Rent Agreement - Ali Raza and Bilal Ahmed",
    status: "draft",
    missing_count: 0,
    created_at: "2026-12-08T10:00:00Z",
    updated_at: "2026-12-08T10:05:00Z",
    values,
    sources: {},
    errors: {},
    rendered: rendered(values, []),
    ...overrides,
  };
}

export function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}
