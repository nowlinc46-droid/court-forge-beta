import { useMemo, useState, type CSSProperties } from "react";
import { api, ApiError, type TenantIntakeCandidate } from "../api";
import {
  deriveTenantPilotSafetyState,
  getEventDateStatus,
  findConflictingHearingDates,
  getConfirmedEventDate,
  getTenantFactStatus,
  type TenantEvictionPosture,
  type TenantFactStatus,
} from "./tenantEvictionIntake";

const postures: { id: TenantEvictionPosture; label: string }[] = [
  { id: "notice", label: "Notice" },
  { id: "court_papers", label: "Court papers / citation" },
  { id: "hearing", label: "Hearing" },
  { id: "judgment", label: "Judgment" },
  { id: "writ_lockout", label: "Writ / lockout" },
  { id: "unsure", label: "Not sure" },
];

const statusLabels: Record<TenantFactStatus, string> = {
  reported: "Reported",
  extracted_needs_review: "Extracted — needs review",
  confirmed_by_user: "Confirmed by you",
  court_record_supported: "Court-record-supported",
  unknown_or_conflicting: "Unknown / conflicting",
};

const pilotButtonStyle: CSSProperties = {
  border: "1px solid rgba(212,168,67,0.65)",
  borderRadius: 9,
  padding: "9px 12px",
  background: "rgba(15,23,42,0.75)",
  color: "#f4efe4",
  cursor: "pointer",
  fontWeight: 700,
};

export function TenantEvictionIntakePilot(props: {
  caseId: string;
  busy: boolean;
  setBusy: (busy: boolean) => void;
  onFallback: () => void;
}) {
  const [role, setRole] = useState<"tenant" | "other" | null>(null);
  const [texasResidential, setTexasResidential] = useState<"yes" | "no" | "unsure" | null>(null);
  const [selectedPostures, setSelectedPostures] = useState<TenantEvictionPosture[]>([]);
  const [lockout, setLockout] = useState<"yes" | "no" | "unsure">("no");
  const [imminentDateUnclear, setImminentDateUnclear] = useState(false);
  const [story, setStory] = useState("");
  const [reportedStory, setReportedStory] = useState("");
  const [candidates, setCandidates] = useState<TenantIntakeCandidate[]>([]);
  const [confirmedCandidateIds, setConfirmedCandidateIds] = useState<string[]>([]);
  const [nextQuestion, setNextQuestion] = useState("");
  const [provider, setProvider] = useState("");
  const [error, setError] = useState("");

  const facts = candidates.map((candidate) => ({
    id: candidate.id,
    kind: "event" as const,
    text: candidate.text,
    occurred_on: candidate.occurred_on,
    confirmed: candidate.confirmed || confirmedCandidateIds.includes(candidate.id),
    source: candidate.source_document_id ? "doc" : "voice",
  }));
  const hearingConflict = useMemo(() => findConflictingHearingDates(facts), [facts]);
  const safety = deriveTenantPilotSafetyState({
    postures: selectedPostures,
    lockout,
    imminentDateUnclear,
    conflictingHearingDates: Boolean(hearingConflict),
  });
  const inPilotScope = role === "tenant" && texasResidential === "yes";

  const submitStory = async () => {
    if (!inPilotScope || story.trim().length < 10) return;
    props.setBusy(true);
    setError("");
    try {
      const submittedStory = story.trim();
      const result = await api.tenantStoryPreview(props.caseId, submittedStory);
      setReportedStory((current) => current ? `${current}\n\n${submittedStory}` : submittedStory);
      setStory("");
      setCandidates((current) => [...current, ...result.candidates]);
      setNextQuestion(result.missing_questions[0] ?? "");
      setProvider(result.provider);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not save this story right now.");
    } finally {
      props.setBusy(false);
    }
  };

  const uploadDocument = async (file: File) => {
    if (!inPilotScope) return;
    props.setBusy(true);
    setError("");
    try {
      const result = await api.tenantDocumentPreview(props.caseId, file);
      setCandidates((current) => [...current, ...result.candidates]);
      setNextQuestion(result.missing_questions[0] ?? "");
      setProvider(result.provider);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not upload this document right now.");
    } finally {
      props.setBusy(false);
    }
  };

  const togglePosture = (posture: TenantEvictionPosture) => {
    setSelectedPostures((current) => {
      if (posture === "unsure") return current.includes(posture) ? [] : ["unsure"];
      const withoutUnsure = current.filter((value) => value !== "unsure");
      return withoutUnsure.includes(posture)
        ? withoutUnsure.filter((value) => value !== posture)
        : [...withoutUnsure, posture];
    });
  };

  const outOfScope = role === "other" || texasResidential === "no" || texasResidential === "unsure";

  return (
    <section
      aria-label="Texas tenant story-first intake"
      style={{ display: "flex", flexDirection: "column", gap: 14, padding: 14, borderRadius: 12, background: "rgba(15,23,42,0.72)", border: "1px solid rgba(212,168,67,0.55)" }}
    >
      <header>
        <div style={{ color: "#f2c14e", fontWeight: 800, fontSize: 16 }}>Start with your story</div>
        <div style={{ color: "#cbd5e1", fontSize: 12.5, marginTop: 5 }}>
          A Texas residential-tenant pilot. It organizes reported information and document-extracted candidates; it does not decide whether a notice or service is valid or calculate a deadline.
        </div>
      </header>

      <div>
        <div style={{ fontWeight: 700, marginBottom: 7 }}>Are you the tenant or occupant?</div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {(["tenant", "other"] as const).map((value) => (
            <button key={value} type="button" aria-pressed={role === value} style={pilotButtonStyle} onClick={() => setRole(value)}>
              {value === "tenant" ? "Tenant / occupant" : "Landlord / someone else"}
            </button>
          ))}
        </div>
      </div>

      {role === "tenant" ? (
        <div>
          <div style={{ fontWeight: 700, marginBottom: 7 }}>Is this a residential rental property in Texas?</div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {(["yes", "no", "unsure"] as const).map((value) => (
              <button key={value} type="button" aria-pressed={texasResidential === value} style={pilotButtonStyle} onClick={() => setTexasResidential(value)}>
                {value === "yes" ? "Yes" : value === "no" ? "No" : "Not sure"}
              </button>
            ))}
          </div>
        </div>
      ) : null}

      {outOfScope ? (
        <div role="status" style={{ padding: 10, borderRadius: 8, background: "rgba(212,168,67,0.16)" }}>
          This guided pilot is limited to a tenant or occupant in a Texas residential rental. The existing housing intake remains available.
        </div>
      ) : null}

      {inPilotScope ? (
        <>
          <div>
            <div style={{ fontWeight: 700, marginBottom: 7 }}>Which best matches what you have received? Select all that apply, or choose unsure.</div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {postures.map(({ id, label }) => (
                <button
                  key={id}
                  type="button"
                  aria-pressed={selectedPostures.includes(id)}
                  style={{ ...pilotButtonStyle, background: selectedPostures.includes(id) ? "rgba(31,58,95,0.95)" : pilotButtonStyle.background }}
                  onClick={() => togglePosture(id)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <div style={{ fontWeight: 700, marginBottom: 7 }}>Is there an active or possible lockout?</div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {(["yes", "no", "unsure"] as const).map((value) => (
                <button key={value} type="button" aria-pressed={lockout === value} style={pilotButtonStyle} onClick={() => setLockout(value)}>
                  {value === "yes" ? "Yes" : value === "no" ? "No" : "Not sure"}
                </button>
              ))}
              <label style={{ display: "flex", gap: 7, alignItems: "center", fontSize: 12.5 }}>
                <input type="checkbox" checked={imminentDateUnclear} onChange={(event) => setImminentDateUnclear(event.target.checked)} />
                A date may be soon, but I cannot verify it
              </label>
            </div>
          </div>

          {safety.urgent ? (
            <div role="alert" style={{ padding: 12, borderRadius: 9, background: "rgba(127,29,29,0.36)", border: "1px solid #f87171", color: "#fee2e2" }}>
              <b>Prompt verification needed.</b> Verify any hearing, judgment, writ, lockout, or unclear imminent date directly with the court or a qualified Texas legal-aid/attorney resource. This pilot does not determine legal validity or compute time.
            </div>
          ) : null}

          {hearingConflict ? (
            <div role="alert" style={{ color: "#fde68a" }}>
              Conflicting hearing-date candidates: {hearingConflict.dates.join(" and ")}. Neither date is selected as correct.
            </div>
          ) : null}

          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <label htmlFor="tenant-eviction-story" style={{ fontWeight: 700 }}>What happened?</label>
            <textarea
              id="tenant-eviction-story"
              rows={4}
              value={story}
              onChange={(event) => setStory(event.target.value)}
              placeholder={nextQuestion ? `Answer this question: ${nextQuestion}` : "Tell us what happened in your own words. Include what you received and what dates you are unsure about."}
              style={{ width: "100%", boxSizing: "border-box", borderRadius: 8, padding: 10 }}
            />
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
              <label style={{ ...pilotButtonStyle, cursor: props.busy ? "not-allowed" : "pointer" }}>
                Temporarily extract PDF/TXT (not added to case file)
                <input
                  type="file"
                  accept=".pdf,.txt"
                  disabled={props.busy}
                  style={{ display: "none" }}
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file) void uploadDocument(file);
                    event.target.value = "";
                  }}
                />
              </label>
              <button type="button" disabled={props.busy || story.trim().length < 10} style={pilotButtonStyle} onClick={() => void submitStory()}>
                Review story suggestions
              </button>
            </div>
          </div>

          {error ? <div role="alert" style={{ color: "#fca5a5" }}>{error}</div> : null}

          {reportedStory ? (
            <div style={{ padding: 10, borderLeft: "3px solid #93c5fd", background: "rgba(31,58,95,0.24)" }}>
              <b>Reported by you · not independently verified · temporary preview</b>
              <div style={{ whiteSpace: "pre-wrap", marginTop: 5 }}>{reportedStory}</div>
            </div>
          ) : null}

          {nextQuestion ? (
            <div style={{ padding: 10, borderRadius: 8, background: "rgba(31,58,95,0.32)" }}>
              <b>Suggested next factual question</b>
              <div style={{ marginTop: 5 }}>{nextQuestion}</div>
              <div style={{ color: "#94a3b8", fontSize: 11, marginTop: 4 }}>
                {provider === "google_gemini" || provider === "gemini"
                  ? "AI-assisted factual prompt; not a legal conclusion."
                  : "Offline factual prompt; not a legal conclusion."}
              </div>
            </div>
          ) : null}

          {facts.length ? (
            <div>
              <b>Items to review</b>
              <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 8 }}>
                {candidates.map((candidate) => (
                  <FactCandidate
                    key={candidate.id}
                    candidate={candidate}
                    conflicting={Boolean(hearingConflict?.factIds.includes(candidate.id))}
                    confirmed={confirmedCandidateIds.includes(candidate.id)}
                    onConfirm={() =>
                      setConfirmedCandidateIds((current) =>
                        current.includes(candidate.id)
                          ? current.filter((id) => id !== candidate.id)
                          : [...current, candidate.id],
                      )
                    }
                  />
                ))}
              </div>
              <div style={{ color: "#94a3b8", fontSize: 11, marginTop: 8 }}>
                These are temporary candidates, not case-file facts. Uploading a document does not authenticate it; this pilot does not label an upload as court-record-supported.
              </div>
            </div>
          ) : null}
        </>
      ) : null}

      <div style={{ display: "flex", justifyContent: "flex-end" }}>
        <button type="button" style={pilotButtonStyle} onClick={props.onFallback}>
          Use existing housing intake
        </button>
      </div>
    </section>
  );
}

function FactCandidate(props: {
  candidate: TenantIntakeCandidate;
  conflicting: boolean;
  confirmed: boolean;
  onConfirm: () => void;
}) {
  const { candidate } = props;
  const fact = {
    id: candidate.id,
    kind: "event" as const,
    text: candidate.text,
    occurred_on: candidate.occurred_on,
    confirmed: props.confirmed,
    source: candidate.source_document_id ? "doc" : "voice",
  };
  const status = getTenantFactStatus(fact, props.conflicting);
  const dateStatus = getEventDateStatus(fact);
  const confirmedDate = getConfirmedEventDate(fact);
  return (
    <article style={{ padding: 10, borderRadius: 8, background: "rgba(30,41,59,0.75)", border: "1px solid rgba(148,163,184,0.28)" }}>
      <div style={{ fontSize: 11, color: "#93c5fd", fontWeight: 800 }}>{statusLabels[status]}</div>
      <div style={{ marginTop: 4 }}>{fact.text}</div>
      {candidate.source_document_id ? (
        <div style={{ fontSize: 11, color: "#94a3b8", marginTop: 4 }}>
          Source: {candidate.source_filename || "uploaded document"} · temporary document ID {candidate.source_document_id}
          {candidate.source_page ? ` · page ${candidate.source_page}` : ""}
        </div>
      ) : (
        <div style={{ fontSize: 11, color: "#94a3b8", marginTop: 4 }}>Source: your reported story</div>
      )}
      {candidate.quote ? <blockquote style={{ margin: "6px 0 0", color: "#cbd5e1", fontSize: 12 }}>“{candidate.quote}”</blockquote> : null}
      {dateStatus === "pending_confirmation" ? (
        <div style={{ fontSize: 11, color: "#fde68a", marginTop: 5 }}>
          Date candidate: {candidate.occurred_on}. It remains unconfirmed and is not used as an event date or deadline here.
        </div>
      ) : null}
      {dateStatus === "unknown_or_illegible" ? <div style={{ fontSize: 11, color: "#fde68a", marginTop: 5 }}>Date: unknown or not legible from this extraction.</div> : null}
      {confirmedDate ? <div style={{ fontSize: 11, marginTop: 5 }}>User-confirmed event date for this preview only: {confirmedDate}</div> : null}
      <button type="button" style={{ ...pilotButtonStyle, marginTop: 7 }} onClick={props.onConfirm}>
        {props.confirmed ? "Undo preview confirmation" : "Confirm for this preview"}
      </button>
      <div style={{ fontSize: 10.5, color: "#94a3b8", marginTop: 4 }}>Confirmation records your review only; it does not authenticate the document or add the item to the case record.</div>
    </article>
  );
}
