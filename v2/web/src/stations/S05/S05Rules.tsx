import { useEffect, useState } from "react";
import { api, ApiError, type RuleBook, type S05Data } from "../../api";
import { speak } from "../../edu/speak";
import { useUi } from "../../store";

/** Station 5 actions: tap glowing rule books filtered to your role & court tier; each speaks aloud. */
export function S05Rules(props: { locked: boolean }) {
  const { caseData, bumpGate } = useUi();
  const [data, setData] = useState<S05Data | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (caseData) api.getS05(caseData.id).then(setData).catch(() => setErr("Could not load rule books."));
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
      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
