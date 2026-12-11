/**
 * Dedicated Plain-Language Education Drawers for each physical object on the 3D Clerk's Desk.
 * Follows NCSC/SRLN ("Legal Information vs. Legal Advice"), Federal Plain Writing Act (Pub. L. 111-274),
 * Cal. R. Ct. 10.960 neutrality, and Visual Legal Design patterns.
 *
 * Strictly educational & non-UPL: explains ONLY how that specific clerk-counter concept works,
 * with LLM-gated in-app Single-Rule links (unseen until matched verbatim by the LLM).
 */
import type { CaseDetail, LanguageCode } from '../api/client';
import type { ClerkStationId } from '../scene/rotundaScene';
import { renderTxRuleChip } from './texasRuleChips';

export interface DeskEduView {
  kicker: string;
  title: string;
  html: string;
}

function esc(s: string): string {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function renderClerkDeskEdu(
  caseData: CaseDetail,
  station: ClerkStationId,
  lang: LanguageCode,
): DeskEduView | null {
  const es = lang === 'es';
  const isPlaintiff =
    caseData.party_role === 'plaintiff' ||
    caseData.proceeding_type === 'civil_plaintiff' ||
    (caseData.proceeding_type === 'business_litigation' && caseData.party_role === 'plaintiff');
  const isJudgment = Boolean(caseData.judgment_entered);
  const portal = caseData.cartridge.efiling_portal || 'your local court portal';
  const jurisShort = caseData.cartridge.short;

  const nonUplFooter = `
    <div style="font-size:10.5px;color:var(--muted);padding:8px 10px;border-radius:8px;background:rgba(255,255,255,0.03);border:1px solid var(--border);margin-top:6px">
      <strong>🛡 Plain-Language Education Only (NCSC / SRLN Standard):</strong> This guide explains how court clerk counters work in general — never legal advice. You decide what to file and how to handle your case.
    </div>
  `;

  if (station === 'clerk_filing' || station === 'clerk_appeals') {
    const isAppeal = station === 'clerk_appeals' || isJudgment;
    const title = isAppeal
      ? es
        ? '1. Pedir Apelación (Educación)'
        : '1. Filing an Appeal Notice'
      : isPlaintiff
        ? es
          ? '1. Iniciar tu Caso (Educación)'
          : '1. Starting Your Case (Filing a Claim)'
        : es
          ? '1. Enviar tu Respuesta (Educación)'
          : '1. Filing Your Written Reply';

    const ruleChip = renderTxRuleChip(caseData, isAppeal ? 'appeals_window' : 'clerk_filing');

    return {
      kicker: 'DESK STATION 1 · PLAIN-LANGUAGE EDUCATION',
      title,
      html: `
        <div class="callout" style="border-left-color:var(--brass-bright)">
          <strong>In 1 Plain Sentence:</strong> ${
            isAppeal
              ? 'An Appeal Notice tells the court in writing—before a strict deadline—that you are asking a higher court to review the judge’s final decision.'
              : isPlaintiff
                ? 'Filing starts an official court case by giving the Clerk your plain written story of what happened and what you are asking the court to do.'
                : 'Filing a Written Reply tells the court you are participating in the case—which stops an automatic loss (called a “Default Judgment”) from happening without a hearing.'
          }
        </div>
        ${ruleChip}
        <div class="card">
          <h4>Visual Flow — What Happens When You File</h4>
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:6px;text-align:center;font-size:11px">
            <div style="padding:8px 6px;border-radius:8px;background:rgba(212,168,79,0.10);border:1px solid var(--border-brass)">
              <div style="font-size:18px;margin-bottom:3px">📝</div>
              <strong>1. Review &amp; Sign</strong>
              <div style="color:var(--muted);margin-top:2px">Check names, court &amp; signature</div>
            </div>
            <div style="padding:8px 6px;border-radius:8px;background:rgba(88,166,255,0.10);border:1px solid rgba(88,166,255,0.35)">
              <div style="font-size:18px;margin-bottom:3px">📤</div>
              <strong>2. Submit Copy</strong>
              <div style="color:var(--muted);margin-top:2px">Upload on ${esc(portal)} or bring 3 paper copies</div>
            </div>
            <div style="padding:8px 6px;border-radius:8px;background:rgba(63,185,80,0.10);border:1px solid rgba(63,185,80,0.35)">
              <div style="font-size:18px;margin-bottom:3px">🏛️</div>
              <strong>3. Clerk Stamps It</strong>
              <div style="color:var(--muted);margin-top:2px">Your paper enters the official docket</div>
            </div>
          </div>
        </div>
        <div class="card">
          <h4>What the Clerk Checks Before Accepting It</h4>
          <p style="line-height:1.55">
            • <strong>Right Court &amp; Case #:</strong> Matches the top of your court papers.<br>
            • <strong>Readable PDF (if e-filing):</strong> Separate main paper (“Lead Document”) from supporting proof (“Attachments”).<br>
            • <strong>Signature &amp; Contact Info:</strong> Your name, address, phone, and email so the court can notify you of hearing dates.<br>
            • <strong>Fee or Fee Help Form:</strong> Either the filing fee or a Fee Waiver form attached separately.
          </p>
        </div>
        <div class="card">
          <h4>Common Mistake People Avoid Here</h4>
          <p>A court clerk <strong>does not decide who is right</strong>—they only check that your paper is clean, signed, and in the right court. Never wait until the last hour of a deadline in case the clerk asks you to fix a formatting detail.</p>
        </div>
        ${nonUplFooter}
      `,
    };
  }

  if (station === 'clerk_pii') {
    const piiCount = caseData.matrix_summary?.counts?.pii_flags_total ?? 0;
    const ruleChip = renderTxRuleChip(caseData, 'clerk_pii');
    return {
      kicker: 'DESK STATION 2 · PLAIN-LANGUAGE EDUCATION',
      title: es ? '2. Ocultar Información Privada' : '2. Hiding Private Info Before Filing',
      html: `
        <div class="callout" style="border-left-color:#fbbf24">
          <strong>In 1 Plain Sentence:</strong> Court files are usually <strong>public records</strong>, so courts require you to black out sensitive personal numbers on copies you file—while keeping your untouched original safe in your Vault.
        </div>
        ${ruleChip}
        <div class="card">
          <h4>Visual Guide — What Gets Blacked Out vs. Kept</h4>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:6px;font-size:11.5px">
            <div style="padding:8px;border-radius:8px;background:rgba(248,81,73,0.10);border:1px solid rgba(248,81,73,0.35)">
              <strong style="color:#fca5a5">██ MUST HIDE ON FILED COPIES</strong>
              <div style="color:#dbe7f4;margin-top:4px;line-height:1.45">
                • Social Security numbers<br>
                • Bank &amp; credit card numbers<br>
                • Driver’s license / tax IDs<br>
                • Full names &amp; birthdates of minor children
              </div>
            </div>
            <div style="padding:8px;border-radius:8px;background:rgba(63,185,80,0.10);border:1px solid rgba(63,185,80,0.35)">
              <strong style="color:#7ee787">✓ SAFE TO SHOW</strong>
              <div style="color:#dbe7f4;margin-top:4px;line-height:1.45">
                • Last 4 digits (if needed to match a receipt)<br>
                • Dates &amp; dollar amounts<br>
                • Adult party names &amp; business names<br>
                • Your untouched Vault original (stays private!)
              </div>
            </div>
          </div>
        </div>
        <div class="card">
          <h4>Why Clerks Bounce Unredacted Files (${esc(jurisShort)})</h4>
          <p>About <strong>1 in 4 pro se e-filing rejections</strong> happen because a bank receipt, lease, or email attachment still had an unmasked account number or SSN. ${
            piiCount > 0
              ? `CourtForge currently sees <strong>${piiCount} private number(s)</strong> in your uploaded exhibits and automatically masks them on filing copies.`
              : 'CourtForge checks every page automatically before you build an e-file copy.'
          }</p>
        </div>
        ${nonUplFooter}
      `,
    };
  }

  if (station === 'clerk_service') {
    const ruleChip = renderTxRuleChip(caseData, 'clerk_service');
    return {
      kicker: 'DESK STATION 3 · PLAIN-LANGUAGE EDUCATION',
      title: es ? '3. Enviar su Copia (Notificación)' : '3. Sending the Other Side Their Copy',
      html: `
        <div class="callout" style="border-left-color:#7dd3fc">
          <strong>In 1 Plain Sentence:</strong> Courts require <strong>fair notice</strong>—almost every paper you give the Court Clerk must also be delivered (“served”) to the other side, along with written proof of how and when you sent it.
        </div>
        ${ruleChip}
        <div class="card">
          <h4>Filing vs. Serving (The #1 Concept at the Clerk’s Counter)</h4>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:6px;font-size:11.5px">
            <div style="padding:8px;border-radius:8px;background:rgba(212,168,79,0.10);border:1px solid var(--border-brass)">
              <strong style="color:var(--brass-bright)">🏛️ FILING</strong>
              <div style="color:#dbe7f4;margin-top:4px;line-height:1.45">
                Giving your paper to the <strong>Court Clerk</strong> so it goes into the judge’s official file.
              </div>
            </div>
            <div style="padding:8px;border-radius:8px;background:rgba(88,166,255,0.10);border:1px solid rgba(88,166,255,0.35)">
              <strong style="color:#7dd3fc">✉️ SERVING</strong>
              <div style="color:#dbe7f4;margin-top:4px;line-height:1.45">
                Delivering an exact copy to the <strong>other party (or their lawyer)</strong> so there are no secret filings.
              </div>
            </div>
          </div>
        </div>
        <div class="card">
          <h4>Two Different Kinds of Delivery</h4>
          <p style="line-height:1.55">
            • <strong>Starting a Brand-New Case (“Initial Service”):</strong> Usually requires an official third party (Constable, Sheriff, Clerk certified mail, or licensed process server)—you normally cannot hand-deliver your own opening lawsuit.<br>
            • <strong>Later Papers (Replies, Motions, Exhibits):</strong> Usually delivered via the e-file portal’s e-Service checkbox, USPS Certified Mail (keep the green receipt!), or email/mail allowed by court rules, plus a signed <strong>Certificate of Service</strong> at the bottom of your paper.
          </p>
        </div>
        ${nonUplFooter}
      `,
    };
  }

  if (station === 'clerk_receipt') {
    const ruleChip = renderTxRuleChip(caseData, 'clerk_filing');
    return {
      kicker: 'DESK STATION 4 · PLAIN-LANGUAGE EDUCATION',
      title: es ? '4. Ayuda de Cuotas y Recibos' : '4. Fee Help & Saving Your Clerk Receipt',
      html: `
        <div class="callout" style="border-left-color:#7ee787">
          <strong>In 1 Plain Sentence:</strong> You should never lose access to court simply because you cannot afford filing fees—and once anything is filed, your <strong>Clerk Envelope # or File-Stamped Copy</strong> is your proof you met the deadline.
        </div>
        ${ruleChip}
        <div class="card">
          <h4>How Fee Help (Fee Waivers) Work</h4>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:6px;font-size:11.5px">
            <div style="padding:8px;border-radius:8px;background:rgba(63,185,80,0.10);border:1px solid rgba(63,185,80,0.35)">
              <strong style="color:#7ee787">💚 What It Covers</strong>
              <div style="color:#dbe7f4;margin-top:4px;line-height:1.45">
                Sworn form (e.g., Statement of Inability to Afford Court Costs) showing income, household expenses, or public benefits to request $0 filing fees.
              </div>
            </div>
            <div style="padding:8px;border-radius:8px;background:rgba(212,168,79,0.10);border:1px solid var(--border-brass)">
              <strong style="color:var(--brass-bright)">⚠ Important Distinction</strong>
              <div style="color:#e9d9b4;margin-top:4px;line-height:1.45">
                A fee waiver covers <strong>court clerk fees</strong>—in special cases like nonpayment eviction appeals, separate rent-registry deposit rules can still apply.
              </div>
            </div>
          </div>
        </div>
        <div class="card">
          <h4>Why Your Clerk Receipt Matters So Much</h4>
          <p style="line-height:1.55">
            • <strong>If You E-File:</strong> The portal gives you an <strong>Envelope #</strong> right away, and later emails an <em>Accepted / File-Stamped PDF</em>. Save both!<br>
            • <strong>If You File on Paper:</strong> Bring <strong>3 identical copies</strong> and ask the clerk to stamp your personal copy with the court’s date-and-time stamp before you walk away.
          </p>
        </div>
        ${nonUplFooter}
      `,
    };
  }

  return null;
}
