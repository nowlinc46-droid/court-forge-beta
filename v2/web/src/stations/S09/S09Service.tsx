import { useEffect, useState } from "react";
import { api, ApiError, type S09Data } from "../../api";
import { DropZone } from "../../input/cards";
import { DateTap } from "../../input/DateTap";
import { PickList } from "../../input/primitives";
import { useUi } from "../../store";

/** Station 9 actions: Clerk Window 2 — Citation & Service of Process (Plaintiff) or TRCP 21a Answer Service (Defendant). */
export function S09Service(props: { locked: boolean }) {
  const { caseData, setCase, bumpGate, setServiceBadge } = useUi();
  const [data, setData] = useState<S09Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const accept = (d: S09Data) => {
    setData(d);
    if (d.answer_clock) {
      setServiceBadge(`Served · Due ${d.answer_clock.due_display}`);
    } else if (d.event?.served_on) {
      setServiceBadge(d.role === "defendant" ? "Answer Served (TRCP 21a)" : "Citation Served");
    }
  };

  useEffect(() => {
    if (caseData) api.getS09(caseData.id).then(accept).catch(() => setErr("Could not load Service Dispatch."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">Service Dispatch unlocks after Clerk Window 1. Its lesson is open now.</p>;
  if (!data) return <p className="soon">Opening Clerk Window 2…</p>;

  const id = caseData.id;
  const isDef = data.role === "defendant";
  const isBc = ((caseData as { jurisdiction?: string }).jurisdiction || "TX").toUpperCase() === "BC";

  const run = async (fn: () => Promise<S09Data>) => {
    setErr("");
    setBusy(true);
    try {
      accept(await fn());
      const refreshed = await api.getCase(id).catch(() => null);
      if (refreshed) setCase(refreshed);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="station-actions">
      {!isDef ? (
        <p className="role-note">
          {isBc ? (
            <><b>BCSC Rule 4-3 (Personal Service):</b> Serve the filed Form 1 Notice of Civil Claim personally on each Defendant and file a sworn Form 15 Affidavit of Personal Service (Rule 4-6).</>
          ) : (
            <><b>TRCP 103 Rule:</b> As Plaintiff, you cannot hand-deliver your own lawsuit. Use a Constable, Sheriff, Certified Process Server, or the Clerk.</>
          )}
        </p>
      ) : (
        <p className="role-note">
          {isBc ? (
            <><b>BCSC Rule 4-2 (Ordinary Service):</b> Serve a copy of your filed Form 2 Response to Civil Claim on the Plaintiff&apos;s address for service within 21 days (Rule 3-3).</>
          ) : (
            <><b>TRCP 21a Rule:</b> Send a copy of your filed Original Answer to Plaintiff (or Plaintiff&apos;s lawyer) and keep proof of delivery.</>
          )}
        </p>
      )}

      {!isDef ? (
        <div
          style={{
            padding: 10,
            borderRadius: 9,
            background: "rgba(18,25,38,0.85)",
            border: "1px solid rgba(212,168,67,0.38)",
            display: "flex",
            flexDirection: "column",
            gap: 8,
            marginBottom: 8,
          }}
        >
          <b style={{ fontSize: 12, color: "#f2c14e" }}>
            3-State Service Chain (Only Return of Service greens S09 &amp; arms Answer clock)
          </b>
          <div className="pick-row">
            <button
              type="button"
              className={"chip chip-mini" + (data.service_chain?.citation_requested_on ? " chip-on" : "")}
              disabled={busy}
              onClick={() => void run(() => api.logS09CitationRequest(id))}
            >
              <span>
                {data.service_chain?.citation_requested_on
                  ? `✓ 1 · Citation Requested (${data.service_chain.citation_requested_on})`
                  : "1 · Mark Citation Requested (waiting state)"}
              </span>
            </button>
          </div>
          {data.service_chain?.issued_citation ? (
            <small className="locker-file">
              ✓ 2 · Issued Citation + Petition copy on file ({data.service_chain.issued_citation.filename}) — dispatch to constable/server.
            </small>
          ) : (
            <DropZone
              busy={busy}
              label="2 · Drop Court-Issued Citation + Petition Copy (optional — does not prove service)"
              accept=".pdf,.txt,image/*"
              onFile={(f) => void run(() => api.uploadS09IssuedCitation(id, f))}
            />
          )}
        </div>
      ) : null}

      {isDef ? (
        <div
          style={{
            padding: 10,
            borderRadius: 9,
            background: "rgba(18,25,38,0.85)",
            border: "1px solid rgba(212,168,67,0.38)",
            display: "flex",
            flexDirection: "column",
            gap: 8,
            marginBottom: 8,
          }}
        >
          <b style={{ fontSize: 12, color: "#f2c14e" }}>
            Incoming Served Citation + Petition Copy (Defendant — PENDING Review)
          </b>
          {data.service_chain?.issued_citation ? (
            data.service_chain.issued_citation.confirmed ? (
              <p className="run-badge" style={{ margin: 0 }}>
                ✓ Served Citation confirmed ({data.service_chain.issued_citation.filename}
                {data.service_chain.issued_citation.parsed_cause_number
                  ? ` · Cause ${data.service_chain.issued_citation.parsed_cause_number}`
                  : ""}
                )
              </p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 12 }}>
                <div>
                  ⏳ <b>PENDING REVIEW:</b> {data.service_chain.issued_citation.filename}
                  {data.service_chain.issued_citation.parsed_cause_number
                    ? ` · Detected Cause No.: ${data.service_chain.issued_citation.parsed_cause_number}`
                    : ""}
                </div>
                <button
                  type="button"
                  className="tap tap-go"
                  disabled={busy}
                  onClick={() =>
                    void run(() =>
                      api.confirmS09IssuedCitation(id, {
                        cause_number: data.service_chain?.issued_citation?.parsed_cause_number || undefined,
                        served_on: data.event?.served_on || undefined,
                      }),
                    )
                  }
                >
                  ✓ Confirm Served Citation Details (Does Not Mark You as Petitioner)
                </button>
              </div>
            )
          ) : (
            <DropZone
              busy={busy}
              label="Drop the Citation + Petition Copy You Were Served With (.pdf / photo)"
              hint="Extracts cause number PENDING — never marks Defendant as having filed the Petition."
              accept=".pdf,.txt,image/*"
              onFile={(f) => void run(() => api.uploadS09IssuedCitation(id, f))}
            />
          )}
        </div>
      ) : null}

      <PickList
        label={isDef ? "1 · How did you send a copy of your Answer?" : "1 · Who served the Citation on Defendant?"}
        disabled={busy}
        value={data.event?.method ?? ""}
        choices={data.methods}
        onPick={(method) => void run(() => api.putS09(id, { method }))}
      />

      <DateTap
        label={isDef ? "2 · Date you served your Answer copy" : "2 · Date Defendant was served"}
        value={data.event?.served_on ?? null}
        max={data.today}
        onPick={(served_on) => void run(() => api.putS09(id, { served_on }))}
      />

      {!isDef && !isBc && caseData.court_tier !== "jp" ? (
        <DateTap
          label="2b · Date Return of Service was filed with Clerk (TRCP 107(h) 10-day clock)"
          value={data.service_chain?.return_filed_on ?? null}
          max={data.today}
          onPick={(return_filed_on) => void run(() => api.putS09(id, { return_filed_on }))}
        />
      ) : null}

      {data.answer_clock ? (
        <div className={"clock clock-" + data.answer_clock.status}>
          <div className="clock-label">Defendant's Answer Deadline (auto-computed)</div>
          <div className="clock-due">{data.answer_clock.due_display}</div>
          <p className="clock-basis">{data.answer_clock.basis}</p>
          <span className="rule">{data.answer_clock.rule_cite}</span>
        </div>
      ) : null}

      {!isDef && !isBc ? (
        <div
          style={{
            padding: "10px 12px",
            borderRadius: 9,
            background: "rgba(31,58,95,0.32)",
            border: "1px solid rgba(212,168,67,0.4)",
            display: "flex",
            flexDirection: "column",
            gap: 8,
            fontSize: 12,
          }}
        >
          <b style={{ color: "#f2c14e" }}>
            {isBc
              ? "🚓 BC Corporate Registry Lookup & Process Server Dispatch"
              : "🚓 Texas Registered Agent Lookup & Process Server Dispatch"}
          </b>
          <div style={{ color: "#cbd5e1" }}>
            {isBc
              ? "Suing a BC corporation or society? Under BCSC Rule 4-3(2)(b), serve at its Registered Office listed on OrgBook BC."
              : "Suing an LLC or Corporation? Texas law (Tex. Bus. Orgs. Code § 5.201) requires serving its official Registered Agent."}
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <a
              className="chip chip-mini doc-link"
              href={isBc ? "https://www.orgbook.gov.bc.ca/" : "https://mycpa.cpa.state.tx.us/coa/"}
              target="_blank"
              rel="noopener noreferrer"
            >
              {isBc
                ? "🔍 Look Up BC Registered Office (OrgBook BC) ↗"
                : "🔍 Look Up TX Registered Agent (Comptroller) ↗"}
            </a>
            <button
              type="button"
              className="chip chip-mini chip-on"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                setErr("");
                try {
                  const res = await api.dispatchProcessServer(id);
                  setData((prev) => (prev ? { ...prev, notice: `✓ ${res.notice}` } : prev));
                  bumpGate();
                } catch (e) {
                  setErr(e instanceof ApiError ? e.message : "Could not dispatch process server.");
                } finally {
                  setBusy(false);
                }
              }}
            >
              🚓 1-Click Dispatch Process Server (Receipt → Vault)
            </button>
          </div>
        </div>
      ) : null}

      <h4 className="step">3 · {isDef ? "Proof of service (optional)" : isBc ? "Affidavit of Personal Service (Form 15 · Rule 4-6)" : "Return of Service (TRCP 107)"}</h4>
      {data.notice ? <p className="run-badge">{data.notice}</p> : null}
      {data.event?.return_uploaded ? <p className="run-badge">✓ Return / Proof of Service on file.</p> : null}
      <DropZone
        busy={busy}
        label={isDef ? "Drop eService receipt or certified-mail green card (optional)" : "Drop the signed Return of Service PDF/photo"}
        accept=".pdf,.txt,image/*"
        onFile={(f) => void run(() => api.uploadS09Return(id, f))}
      />

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
