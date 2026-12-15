import { useEffect, useState } from "react";
import { api, ApiError, type ClockCard, type S03ClaimOption, type S03Data, type S03NoticeOption, type S03PutBody } from "../../api";
import { speak } from "../../edu/speak";
import { DateTap } from "../../input/DateTap";
import { PickList } from "../../input/primitives";
import { useUi } from "../../store";

function daysText(c: ClockCard) {
  if (c.status === "satisfied") return "SATISFIED";
  if (c.status === "overdue") return `${Math.abs(c.days_left)} days ago`;
  if (c.status === "today") return "TODAY";
  return `${c.days_left} day${c.days_left === 1 ? "" : "s"} left`;
}

function ClockFace({ c }: { c: ClockCard }) {
  const say = () => speak(`${c.label}. ${c.due_display}. ${daysText(c)}. ${c.basis}`);
  return (
    <div className={"clock clock-" + c.status}>
      <div className="clock-top">
        <span className="clock-label">{c.label}</span>
        <button type="button" className="pencil" aria-label="Read this clock aloud" onClick={say}>🔊</button>
      </div>
      <div className="clock-due">{c.due_display}</div>
      <div className="clock-left">{daysText(c)}</div>
      <p className="clock-basis">{c.basis}</p>
      {c.roll_note ? <p className="clock-basis">Moved: {c.roll_note.replace(/[()]/g, "")}</p> : null}
      <span className="rule">{c.rule_cite}</span>
    </div>
  );
}

/** Station 3 actions: LLM surfaces neutral Texas rule options from Station 2; user decides what applies; Python computes exact clocks. */
export function S03Clock(props: { locked: boolean }) {
  const { caseData, bumpGate, setClockBadge, view } = useUi();
  const [d, setD] = useState<S03Data | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [showAllRules, setShowAllRules] = useState(false);

  const accept = (x: S03Data) => {
    setD(x);
    const first = x.clocks.find((c) => c.kind === "answer") ?? x.clocks[0];
    if (!first) {
      setClockBadge("", "open");
    } else {
      const tone = first.status === "overdue" || first.status === "today" ? "urgent" : first.status === "soon" ? "soon" : "open";
      setClockBadge(`${first.due_display} · ${daysText(first)}`, tone);
    }
  };

  useEffect(() => {
    if (caseData) api.getS03(caseData.id).then(accept).catch(() => setErr("Could not load the clock."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">The clock unlocks after Station 2. Its lesson is open now.</p>;
  if (!d) return <p className="soon">Loading the clock…</p>;

  const save = async (body: S03PutBody) => {
    setErr("");
    try {
      accept(await api.putS03(caseData.id, body));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    }
  };

  const recheck = async () => {
    setErr("");
    setBusy(true);
    try {
      accept(await api.analyzeS03(caseData.id));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not re-check story.");
    } finally {
      setBusy(false);
    }
  };

  const defendant = caseData.role === "defendant";
  const filedOrServed = caseData.posture !== "pre_suit";
  const claimOptions: S03ClaimOption[] = d.claim_options ?? [];
  const noticeOptions: S03NoticeOption[] = d.notice_options ?? [];
  const surfacedClaimIds = new Set(claimOptions.map((c) => c.id));
  const surfacedNoticeIds = new Set(noticeOptions.map((n) => n.id));
  const extraClaims = (d.claim_families ?? []).filter((f) => !surfacedClaimIds.has(f.id));
  const extraNotices = (d.all_notices ?? []).filter((n) => !surfacedNoticeIds.has(n.id));

  return (
    <div className="station-actions">
      {d.clocks.map((c) => (
        <ClockFace key={c.kind} c={c} />
      ))}

      {defendant ? (
        filedOrServed ? (
          <DateTap
            label="When were you served with the lawsuit papers?"
            value={d.served_on}
            suggested={d.served_on_suggested}
            max={d.today}
            onPick={(v) => void save({ served_on: v })}
          />
        ) : (
          <p className="hint">You haven't been served, so no answer clock is running yet.</p>
        )
      ) : null}

      {/* LLM-surfaced neutral jurisdiction options — user explicitly decides Applies vs Does not apply */}
      <div className="s03-options-box">
        <div className="s03-options-head">
          <div>
            <strong>
              {((caseData as { jurisdiction?: string })?.jurisdiction || "TX") === "BC"
                ? "BC Limitations Engine (BC Limitation Act, s. 6 & BCSC Rules)"
                : "Possible Texas Limitations & Pre-Suit Notices"}
            </strong>
            <p className="hint" style={{ margin: "2px 0 0" }}>
              {claimOptions.length > 0 || noticeOptions.length > 0
                ? "Surfaced from your Station 2 story. Nothing is chosen for you — tap whether each option applies or does not apply."
                : ((caseData as { jurisdiction?: string })?.jurisdiction || "TX") === "BC"
                  ? "Review BC Limitation Act rules below and tap which ones apply to your case."
                  : "Review Texas limitations and pre-suit notice rules below and tap which ones apply to your case."}
            </p>
          </div>
          <button type="button" className="btn-secondary" disabled={busy} onClick={() => void recheck()}>
            {busy ? "Checking…" : "🔄 Re-check claims from story & OCR"}
          </button>
        </div>

        {(d.alternative_flags ?? []).length > 0 ? (
          <div
            style={{
              margin: "8px 0",
              padding: "9px 11px",
              borderRadius: 8,
              background: "rgba(212, 168, 67, 0.12)",
              border: "1px solid rgba(212, 168, 67, 0.55)",
              fontSize: 12,
            }}
          >
            {(d.alternative_flags ?? []).map((fl) => (
              <div key={fl.pair.join(":")} style={{ marginBottom: 4 }}>
                <strong>⚖️ {fl.labels[0]} vs. {fl.labels[1]}</strong>
                <div style={{ marginTop: 2 }}>{fl.note}</div>
                <div style={{ opacity: 0.75, fontSize: 11, marginTop: 2 }}>{fl.cite}</div>
              </div>
            ))}
          </div>
        ) : null}

        {claimOptions.length > 0 ? (
          <div className="s03-option-group">
            <span className="s03-group-label">
              {defendant ? "Statute of Limitations Defense Options (You Decide)" : "Statute of Limitations Options (You Decide)"}
            </span>
            {claimOptions.map((opt) => (
              <div key={opt.id} className={`s03-opt-card s03-opt-${opt.decision}`}>
                <div className="s03-opt-top">
                  <div>
                    <strong>{opt.label}</strong> <span className="rule">{opt.years}-year rule · {opt.cite}</span>
                  </div>
                  <button
                    type="button"
                    className="pencil"
                    aria-label={`Read ${opt.label} aloud`}
                    onClick={() => speak(`${opt.label}. ${opt.years} year general rule under ${opt.cite}. ${opt.reason}`)}
                  >
                    🔊
                  </button>
                </div>
                {opt.reason ? <p className="s03-opt-reason">{opt.reason}</p> : null}
                {(opt.elements_total ?? 0) > 0 ? (
                  <div
                    style={{
                      margin: "6px 0 8px",
                      padding: "8px 10px",
                      borderRadius: 6,
                      background: "rgba(15, 23, 42, 0.45)",
                      border: "1px solid rgba(148, 163, 184, 0.22)",
                      fontSize: 12,
                    }}
                  >
                    <div style={{ fontWeight: 600, marginBottom: 4 }}>
                      {opt.elements_matched ?? 0} of {opt.elements_total} elements mentioned in your facts
                      {(opt.elements_total ?? 0) - (opt.elements_matched ?? 0) > 0
                        ? ` · ${(opt.elements_total ?? 0) - (opt.elements_matched ?? 0)} not yet in facts`
                        : ""}
                    </div>
                    {opt.elements && opt.elements.length > 0 ? (
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 4 }}>
                        {opt.elements.map((el) => (
                          <span
                            key={el.name}
                            className="rule"
                            style={{
                              opacity: el.status === "mentioned" ? 1 : 0.65,
                              borderColor: el.status === "mentioned" ? "rgba(74, 222, 128, 0.55)" : undefined,
                            }}
                            title={el.evidence || "Not yet mentioned in your intake or transcribed documents"}
                          >
                            {el.status === "mentioned" ? "✓ " : "○ "}
                            {el.name}
                          </span>
                        ))}
                      </div>
                    ) : null}
                    {opt.matched_quotes && opt.matched_quotes.length > 0 ? (
                      <div style={{ opacity: 0.85, fontStyle: "italic", marginTop: 4 }}>
                        From your record: “{opt.matched_quotes[0]}”
                      </div>
                    ) : null}
                    {opt.elements_cite ? (
                      <div style={{ opacity: 0.7, fontSize: 11, marginTop: 4 }}>
                        Elements source: {opt.elements_cite}
                      </div>
                    ) : null}
                    {opt.missing_prompts && opt.missing_prompts.length > 0 ? (
                      <div
                        style={{
                          marginTop: 6,
                          paddingTop: 6,
                          borderTop: "1px solid rgba(148, 163, 184, 0.2)",
                        }}
                      >
                        <div style={{ fontWeight: 600, color: "#fbbf24", marginBottom: 3 }}>
                          Missing from your facts (intake guidance):
                        </div>
                        <ul style={{ margin: "0 0 6px 16px", padding: 0 }}>
                          {opt.missing_prompts.map((mp) => (
                            <li key={mp} style={{ marginBottom: 2 }}>{mp}</li>
                          ))}
                        </ul>
                        <button
                          type="button"
                          className="pill"
                          onClick={() => view("S02")}
                        >
                          ↺ Add missing fact in Station 2
                        </button>
                      </div>
                    ) : null}
                  </div>
                ) : null}
                {opt.preview_deadline ? (
                  <div
                    style={{
                      margin: "4px 0 8px",
                      padding: "6px 9px",
                      borderRadius: 6,
                      background:
                        opt.preview_deadline.status === "overdue"
                          ? "rgba(239, 68, 68, 0.15)"
                          : "rgba(56, 189, 248, 0.12)",
                      border:
                        opt.preview_deadline.status === "overdue"
                          ? "1px solid rgba(239, 68, 68, 0.5)"
                          : "1px solid rgba(56, 189, 248, 0.35)",
                      fontSize: 12,
                    }}
                  >
                    <strong>
                      {opt.decision === "applies" ? "Active deadline" : "Preview deadline if this applies"}:
                    </strong>{" "}
                    {opt.preview_deadline.due_display} ({daysText(opt.preview_deadline)})
                    {opt.preview_deadline.trigger_date ? ` · from ${opt.preview_deadline.trigger_date}` : ""}
                  </div>
                ) : (
                  <div style={{ fontSize: 12, opacity: 0.8, margin: "4px 0 8px" }}>
                    ⏱ No incident/breach date in facts yet — pick a date below or in Station 2 to compute deadline.
                  </div>
                )}
                <div className="s03-opt-actions">
                  <button
                    type="button"
                    className={opt.decision === "applies" ? "pill pill-on" : "pill"}
                    onClick={() =>
                      void save({
                        claim_decision: {
                          id: opt.id,
                          decision: "applies",
                          trigger_date: opt.trigger_date ?? opt.suggested_date ?? d.incident_on ?? undefined,
                        },
                      })
                    }
                  >
                    ✓ Applies to my case
                  </button>
                  <button
                    type="button"
                    className={opt.decision === "not_applicable" ? "pill pill-off" : "pill"}
                    onClick={() => void save({ claim_decision: { id: opt.id, decision: "not_applicable" } })}
                  >
                    ✕ Does not apply
                  </button>
                </div>
                {opt.decision === "applies" ? (
                  <div className="s03-opt-date">
                    <DateTap
                      label={defendant ? "When did the alleged breach, debt default, or incident happen?" : `When did it happen? (${opt.label})`}
                      value={opt.trigger_date ?? d.incident_on}
                      suggested={opt.suggested_date}
                      max={d.today}
                      onPick={(v) => void save({ claim_decision: { id: opt.id, decision: "applies", trigger_date: v } })}
                    />
                  </div>
                ) : null}
              </div>
            ))}
          </div>
        ) : null}

        {noticeOptions.length > 0 && !defendant ? (
          <div className="s03-option-group">
            <span className="s03-group-label">Pre-Suit Notice Options (You Decide)</span>
            {noticeOptions.map((opt) => (
              <div key={opt.id} className={`s03-opt-card s03-opt-${opt.decision}`}>
                <div className="s03-opt-top">
                  <div>
                    <strong>{opt.label}</strong> <span className="rule">{opt.wait_days} days · {opt.cite}</span>
                  </div>
                  <button
                    type="button"
                    className="pencil"
                    aria-label={`Read ${opt.label} aloud`}
                    onClick={() => speak(`${opt.label}. ${opt.cite}. ${opt.reason}`)}
                  >
                    🔊
                  </button>
                </div>
                {opt.reason ? <p className="s03-opt-reason">{opt.reason}</p> : null}
                <div className="s03-opt-actions">
                  <button
                    type="button"
                    className={opt.decision === "applies" ? "pill pill-on" : "pill"}
                    onClick={() => void save({ notice_decision: { id: opt.id, decision: "applies" } })}
                  >
                    ✓ Applies to my case
                  </button>
                  <button
                    type="button"
                    className={opt.decision === "not_applicable" ? "pill pill-off" : "pill"}
                    onClick={() => void save({ notice_decision: { id: opt.id, decision: "not_applicable" } })}
                  >
                    ✕ Does not apply
                  </button>
                </div>
                {opt.decision === "applies" ? (
                  <div className="s03-opt-date">
                    {opt.mode === "wait_before_filing" ? (
                      <>
                        <PickList
                          label={`Has this ${opt.wait_days}-day written notice been sent?`}
                          choices={[
                            { id: "sent", label: "Yes, it was sent" },
                            { id: "not_yet", label: "Not yet", hint: `Wait ${opt.wait_days} days after sending before filing` },
                          ]}
                          value={opt.status}
                          onPick={(v) =>
                            void save({
                              notice_decision: {
                                id: opt.id,
                                decision: "applies",
                                status: v as "sent" | "not_yet",
                                trigger_date: opt.trigger_date ?? undefined,
                              },
                            })
                          }
                        />
                        {opt.status === "sent" ? (
                          <DateTap
                            label={opt.date_prompt}
                            value={opt.trigger_date}
                            suggested={opt.suggested_date}
                            max={d.today}
                            onPick={(v) =>
                              void save({ notice_decision: { id: opt.id, decision: "applies", status: "sent", trigger_date: v } })
                            }
                          />
                        ) : null}
                      </>
                    ) : (
                      <DateTap
                        label={opt.date_prompt}
                        value={opt.trigger_date ?? d.incident_on}
                        suggested={opt.suggested_date}
                        max={d.today}
                        onPick={(v) => void save({ notice_decision: { id: opt.id, decision: "applies", trigger_date: v } })}
                      />
                    )}
                  </div>
                ) : null}
              </div>
            ))}
          </div>
        ) : null}

        {/* Always let the user browse & add any other Texas limitations or pre-suit notice rule */}
        {(extraClaims.length > 0 || (!defendant && extraNotices.length > 0)) ? (
          <div className="s03-browse">
            <button type="button" className="btn-secondary" onClick={() => setShowAllRules((v) => !v)}>
              {((caseData as { jurisdiction?: string })?.jurisdiction || "TX") === "BC"
                ? (showAllRules ? "Hide other BC rules" : "+ Browse all BC Limitation Act rules")
                : (showAllRules ? "Hide other Texas rules" : "+ Browse all Texas limitations & pre-suit notices")}
            </button>
            {showAllRules ? (
              <div className="s03-browse-list">
                {extraClaims.length > 0 ? (
                  <div>
                    <span className="s03-group-label">
                      {((caseData as { jurisdiction?: string })?.jurisdiction || "TX") === "BC"
                        ? "Other BC Limitations Rules"
                        : "Other Texas Limitations Rules (Grouped by Domain)"}
                    </span>
                    {(d.domain_buckets ?? []).length > 0 ? (
                      <div style={{ display: "grid", gap: 8, marginTop: 6 }}>
                        {(d.domain_buckets ?? []).map((bucket) => {
                          const items = extraClaims.filter((f) => f.domain === bucket.id);
                          if (!items.length) return null;
                          return (
                            <div key={bucket.id}>
                              <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>{bucket.label}</div>
                              <div className="s03-chip-grid">
                                {items.map((f) => (
                                  <button
                                    key={f.id}
                                    type="button"
                                    className="pill"
                                    onClick={() => void save({ claim_decision: { id: f.id, decision: "applies" } })}
                                  >
                                    + {f.label} ({f.years} yr)
                                  </button>
                                ))}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    ) : (
                      <div className="s03-chip-grid">
                        {extraClaims.map((f) => (
                          <button
                            key={f.id}
                            type="button"
                            className="pill"
                            onClick={() => void save({ claim_decision: { id: f.id, decision: "applies" } })}
                          >
                            + {f.label} ({f.years} yr)
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ) : null}
                {!defendant && extraNotices.length > 0 ? (
                  <div>
                    <span className="s03-group-label">Other Texas Pre-Suit Notices</span>
                    <div className="s03-chip-grid">
                      {extraNotices.map((n) => (
                        <button
                          key={n.id}
                          type="button"
                          className="pill"
                          onClick={() => void save({ notice_decision: { id: n.id, decision: "applies" } })}
                        >
                          + {n.label} ({n.wait_days}d)
                        </button>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>
        ) : null}
      </div>

      <p className="hint">Dates are counted by fixed Texas rules, including weekend and court-holiday rollovers. Always compare with any date printed on your court papers.</p>
      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
