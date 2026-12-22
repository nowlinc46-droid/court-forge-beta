import { useEffect, useState } from "react";
import { api, ApiError, type RuleBook, type S05Data, type S05ResearchData } from "../../api";
import { speak } from "../../edu/speak";
import { useUi } from "../../store";

/** Station 5 actions: tap glowing rule books filtered to your role & court tier; each speaks aloud. */
export function S05Rules(props: { locked: boolean }) {
  const { caseData, bumpGate } = useUi();
  const [data, setData] = useState<S05Data | null>(null);
  const [research, setResearch] = useState<S05ResearchData | null>(null);
  const [researchQuery, setResearchQuery] = useState("");
  const [searchingResearch, setSearchingResearch] = useState(false);
  const [openId, setOpenId] = useState<string | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (caseData) {
      api.getS05(caseData.id).then(setData).catch(() => setErr("Could not load rule books."));
      api.getS05Research(caseData.id).then(setResearch).catch(() => null);
    }
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">The Law Library shelves unlock after the Evidence Vault. Its lesson is open now.</p>;
  if (!data) return <p className="soon">Opening the illuminated shelves…</p>;

  const tapBook = async (b: RuleBook) => {
    setErr("");
    setOpenId(b.id);
    speak(`${b.cite}. ${b.title}. ${b.summary}`);
    if (!b.reviewed) {
      try {
        setData(await api.reviewRule(caseData.id, b.id));
        bumpGate();
      } catch (e) {
        setErr(e instanceof ApiError ? e.message : "Could not record rule review.");
      }
    }
  };

  return (
    <div className="station-actions">
      <p className="hint">
        Tap at least {data.required_count} glowing books to hear the Texas rules for your side ({data.reviewed_count} of {data.books.length} heard).
      </p>
      <div className="shelf-list">
        {data.books.map((b) => (
          <button
            key={b.id}
            type="button"
            className={"rule-book" + (b.reviewed ? " rule-book-done" : "") + (openId === b.id ? " rule-book-open" : "")}
            onClick={() => void tapBook(b)}
          >
            <div className="rule-book-top">
              <span className="rule">{b.cite}</span>
              <b>{b.title}</b>
              <span className="book-mark">{b.reviewed ? "✓" : "🔊"}</span>
            </div>
            {openId === b.id || b.reviewed ? <p className="rule-book-body">{b.summary}</p> : null}
          </button>
        ))}
      </div>
      {research && (research.results?.length ?? 0) > 0 ? (
        <div
          style={{
            marginTop: 12,
            padding: "10px 12px",
            borderRadius: 10,
            background: "rgba(31,58,95,0.28)",
            border: "1px solid rgba(212,168,67,0.38)",
            display: "flex",
            flexDirection: "column",
            gap: 8,
            fontSize: 12,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
            <b style={{ color: "#e8c46b" }}>📚 Primary-Source Appellate Opinions ({research.provider})</b>
            <a className="chip chip-mini" href={research.portal_url} target="_blank" rel="noreferrer">
              Open {research.jurisdiction === "BC" ? "CanLII" : "CourtListener"} ↗
            </a>
          </div>
          <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <input
              type="text"
              data-optional-edit="true"
              value={researchQuery}
              onChange={(e) => setResearchQuery(e.target.value)}
              placeholder="Optional: search TX opinions (e.g. TRCP 510, DTPA, SAPCR)…"
              style={{
                flex: 1,
                minWidth: 0,
                padding: "6px 8px",
                borderRadius: 6,
                border: "1px solid rgba(148,163,184,0.3)",
                background: "rgba(15,23,42,0.8)",
                color: "#f8fafc",
                fontSize: 11.5,
              }}
            />
            <button
              type="button"
              className="chip chip-mini chip-on"
              disabled={searchingResearch}
              onClick={async () => {
                setSearchingResearch(true);
                try {
                  setResearch(await api.getS05Research(caseData.id, researchQuery));
                } catch {
                  /* keep existing results */
                } finally {
                  setSearchingResearch(false);
                }
              }}
            >
              {searchingResearch ? "Searching…" : "🔍 Search"}
            </button>
          </div>
          {research.results.map((item) => (
            <div
              key={`${item.case_name}-${item.citation}`}
              style={{
                padding: "7px 9px",
                borderRadius: 7,
                background: "rgba(15,23,42,0.55)",
                border: "1px solid rgba(148,163,184,0.22)",
                display: "flex",
                flexDirection: "column",
                gap: 3,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "center" }}>
                <b style={{ color: "#f8fafc" }}>{item.case_name}</b>
                <a href={item.url} target="_blank" rel="noreferrer" style={{ color: "#93c5fd", fontSize: 11, whiteSpace: "nowrap" }}>
                  {item.citation} ↗
                </a>
              </div>
              <div style={{ fontSize: 11, color: "#cbd5e1" }}>{item.summary}</div>
            </div>
          ))}
          <div style={{ fontSize: 10.5, color: "#94a3b8" }}>{research.disclaimer}</div>
        </div>
      ) : null}
      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
