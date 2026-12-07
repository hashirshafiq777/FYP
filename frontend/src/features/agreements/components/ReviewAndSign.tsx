import Banner from "../../../components/Banner";
import Button from "../../../components/Button";
import { CheckCircleIcon } from "../../../components/icons";
import type { TranslationKey } from "../../../i18n/en";
import { useI18n } from "../../../i18n/useI18n";
import type { AgreementDetail, PartyRole, SigningRole, TemplateDetail } from "../api";
import SignaturePad from "./SignaturePad";

interface ReviewAndSignProps {
  template: TemplateDetail;
  /** The saved agreement; null while it has never been saved. */
  agreement: AgreementDetail | null;
  /** The form has changes that are not saved: consent and signing wait for a save. */
  dirty: boolean;
  /** Which action is running: "final", "consent_party_1", "sign_witness_2" … */
  busy: string | null;
  onConsent: (party: PartyRole, accepted: boolean) => void;
  onSign: (role: SigningRole, name: string, image: string) => void;
  onRemoveSignature: (role: SigningRole) => void;
  onFinalise: () => void;
  onReopen: () => void;
}

const BLOCKER_LABEL: Record<string, TranslationKey> = {
  missing_details: "agreements.review.blocker.missing_details",
  invalid_details: "agreements.review.blocker.invalid_details",
  open_risks: "agreements.review.blocker.open_risks",
  consent_party_1: "agreements.review.blocker.consent",
  consent_party_2: "agreements.review.blocker.consent",
  signature_party_1: "agreements.review.blocker.signature",
  signature_party_2: "agreements.review.blocker.signature",
};

const PARTIES: PartyRole[] = ["party_1", "party_2"];
const SIGNERS: SigningRole[] = ["party_1", "party_2", "witness_1", "witness_2"];

/**
 * The last step before an agreement is final (R12, R13).
 *
 * Each party sees its own obligations in its own list and ticks its own box;
 * then the parties, and their witnesses if they wish, sign on the screen. The
 * tick boxes belong to this screen, not to the agreement text: the exported
 * file records that each party accepted, and when.
 */
export default function ReviewAndSign({
  template,
  agreement,
  dirty,
  busy,
  onConsent,
  onSign,
  onRemoveSignature,
  onFinalise,
  onReopen,
}: ReviewAndSignProps) {
  const { t, language } = useI18n();
  const partyName = (party: PartyRole) =>
    party === "party_1"
      ? language === "ur" ? template.party_1_ur : template.party_1
      : language === "ur" ? template.party_2_ur : template.party_2;

  if (!agreement || dirty) {
    return (
      <section className="card review" aria-labelledby="review-title">
        <h3 className="review__title" id="review-title">
          {t("agreements.review.title")}
        </h3>
        <p className="review__muted">{t("agreements.review.saveFirst")}</p>
      </section>
    );
  }

  const blockers = agreement.blockers ?? [];
  // Reading and signing only make sense once the text is complete and its risks are settled.
  const textReady = !blockers.some((item) => ["missing_details", "invalid_details", "open_risks"].includes(item));
  const isFinal = agreement.status === "final";
  const terms: Record<PartyRole, string[]> = {
    party_1: agreement.rendered.party_1_terms ?? [],
    party_2: agreement.rendered.party_2_terms ?? [],
  };
  const signerLabel = (role: SigningRole) =>
    agreement.rendered.signatures.find((item) => item.role === role)?.label ?? role;
  const signerName = (role: SigningRole) =>
    agreement.rendered.signatures.find((item) => item.role === role)?.name ?? "";

  return (
    <section className="card review" aria-labelledby="review-title">
      <header className="review__head">
        <h3 className="review__title" id="review-title">
          {t("agreements.review.title")}
        </h3>
        <p className="review__muted">{t("agreements.review.body")}</p>
      </header>

      {isFinal ? (
        <Banner
          tone="success"
          action={
            <Button size="sm" variant="secondary" loading={busy === "final"} onClick={onReopen}>
              {t("agreements.editor.reopen")}
            </Button>
          }
        >
          {t("agreements.review.final")}
        </Banner>
      ) : blockers.length > 0 ? (
        <div className="review__blockers" role="status">
          <p className="review__blockers-title">{t("agreements.review.left")}</p>
          <ol>
            {blockers.map((item) => {
              const party = item.endsWith("party_1") ? "party_1" : item.endsWith("party_2") ? "party_2" : null;
              return (
                <li key={item}>
                  {t(BLOCKER_LABEL[item] ?? "agreements.review.blocker.missing_details", {
                    party: party ? partyName(party) : "",
                  })}
                </li>
              );
            })}
          </ol>
        </div>
      ) : (
        <Banner tone="success">{t("agreements.review.ready")}</Banner>
      )}

      {textReady ? (
        <>
          <div className="review__terms">
            {PARTIES.map((party) => {
              const accepted = Boolean(agreement.consents?.[party]);
              return (
                <article className={`terms${accepted ? " terms--accepted" : ""}`} key={party}>
                  <h4 className="terms__title">{t("agreements.review.termsOf", { party: partyName(party) })}</h4>
                  {/* The agreement is English, so its terms read left to right in both languages. */}
                  <ul className="terms__list" dir="ltr" lang="en">
                    {terms[party].map((term) => (
                      <li key={term}>{term}</li>
                    ))}
                  </ul>
                  <label className="terms__consent">
                    <input
                      type="checkbox"
                      checked={accepted}
                      disabled={busy !== null || isFinal}
                      onChange={(event) => onConsent(party, event.target.checked)}
                    />
                    <span>{t("agreements.review.consent", { party: partyName(party) })}</span>
                  </label>
                </article>
              );
            })}
          </div>

          <div className="review__signatures">
            <h4 className="review__subtitle">{t("agreements.review.signatures")}</h4>
            <p className="review__muted">{t("agreements.review.signaturesHint")}</p>
            <div className="review__pads">
              {SIGNERS.map((role) => (
                <SignaturePad
                  key={role}
                  label={signerLabel(role)}
                  defaultName={signerName(role)}
                  signature={agreement.signatures?.[role] ?? null}
                  disabled={isFinal || (busy !== null && busy !== `sign_${role}`)}
                  busy={busy === `sign_${role}`}
                  onSign={(name, image) => onSign(role, name, image)}
                  onRemove={() => onRemoveSignature(role)}
                />
              ))}
            </div>
          </div>

          {isFinal ? null : (
            <div className="review__finalise">
              <Button
                icon={<CheckCircleIcon size={17} />}
                loading={busy === "final"}
                disabled={blockers.length > 0 || (busy !== null && busy !== "final")}
                onClick={onFinalise}
              >
                {t("agreements.editor.finalise")}
              </Button>
            </div>
          )}
        </>
      ) : null}
    </section>
  );
}
