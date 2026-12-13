import { useEffect, useState } from "react";
import { api, ApiError, type S10Data } from "../../api";
import { DateTap } from "../../input/DateTap";
import { PickList } from "../../input/primitives";
import { useUi } from "../../store";

/** Station 10 actions: Clerk Window 3 — Default Judgment (Plaintiff) or Craddock Motion to Set Aside (Defendant). */
export function S10Default(props: { locked: boolean }) {
  const { caseData, bumpGate } = useUi();
  const [data, setData] = useState<S10Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (caseData) api.getS10(caseData.id).then(setData).catch(() => setErr("Could not load Default & Set-Aside Desk."));
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">This desk only lights up if the answer deadline passed without an answer. Its lesson is open now.</p>;
  if (!data) return <p className="soon">Opening Clerk Window 3…</p>;

  const id = caseData.id;
  const isDef = data.role === "defendant";

  const save = async (body: Partial<S10Data["packet"]>) => {
    setErr("");
    setBusy(true);
    try {
      setData(await api.putS10(id, body));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="station-actions">
      {isDef ? (
        <>
          <h4 className="step">1 · The 3-part Craddock test to undo a default</h4>
          <div className="pick-row">
            <button
              type="button"
              className={"chip" + (data.packet.accident_mistake ? " chip-on" : "")}
              disabled={busy}
              onClick={() => void save({ accident_mistake: !data.packet.accident_mistake })}
            >
              <span>{data.packet.accident_mistake ? "✓ " : "+ "}Failure to answer was accident or mistake</span>
              <small>Not intentional or conscious indifference</small>
            </button>
            <button
              type="button"
              className={"chip" + (data.packet.meritorious_defense ? " chip-on" : "")}
              disabled={busy}
              onClick={() => void save({ meritorious_defense: !data.packet.meritorious_defense })}
            >
              <span>{data.packet.meritorious_defense ? "✓ " : "+ "}I have a meritorious defense</span>
              <small>Supported by facts or exhibits</small>
            </button>
            <button
              type="button"
              className={"chip" + (data.packet.no_delay ? " chip-on" : "")}
              disabled={busy}
              onClick={() => void save({ no_delay: !data.packet.no_delay })}
            >
              <span>{data.packet.no_delay ? "✓ " : "+ "}New trial will not cause undue delay or injury</span>
              <small>Third Craddock element</small>
            </button>
          </div>

          <DateTap
            label="Optional: date the Default Judgment was signed (computes your deadline)"
            value={data.packet.judgment_on}
            max={data.today}
            onPick={(judgment_on) => void save({ judgment_on })}
          />

          {data.set_aside_clock ? (
            <div className={"clock clock-" + data.set_aside_clock.status}>
              <div className="clock-label">{data.set_aside_clock.label}</div>
              <div className="clock-due">{data.set_aside_clock.due_display}</div>
              <span className="rule">{data.set_aside_clock.rule_cite}</span>
            </div>
          ) : null}
        </>
      ) : (
        <>
          <h4 className="step">1 · Required Texas Default Judgment attachments</h4>
          <div className="pick-row">
            <button
              type="button"
              className={"chip" + (data.packet.scra_checked ? " chip-on" : "")}
              disabled={busy}
              onClick={() => void save({ scra_checked: !data.packet.scra_checked })}
            >
              <span>{data.packet.scra_checked ? "✓ " : "+ "}SCRA Military Status Affidavit verified</span>
              <small>Required by federal law (50 U.S.C. § 3931)</small>
            </button>
            <button
              type="button"
              className={"chip" + (data.packet.last_known_address ? " chip-on" : "")}
              disabled={busy}
              onClick={() => void save({ last_known_address: !data.packet.last_known_address })}
            >
              <span>{data.packet.last_known_address ? "✓ " : "+ "}Certificate of Last Known Address</span>
              <small>Required by TRCP 239a</small>
            </button>
          </div>

          <PickList
            label="2 · Are your damages liquidated or unliquidated?"
            disabled={busy}
            value={data.packet.damages_type}
            choices={[
              { id: "liquidated", label: "Liquidated (written contract / receipts)", hint: "Proved by written instrument (TRCP 241)" },
              { id: "unliquidated", label: "Unliquidated (needs hearing)", hint: "Court hears testimony on amount (TRCP 243)" },
            ]}
            onPick={(damages_type) => void save({ damages_type: damages_type as "liquidated" | "unliquidated" })}
          />
        </>
      )}

      {data.packet_ready ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <a
            className="tap tap-go doc-link"
            href={isDef ? "/api/v2/library42/tx_25_set_aside_craddock/pdf" : "/api/v2/library42/tx_24_default_judgment/pdf"}
            download
          >
            ⬇ Download Blank Fillable {isDef ? "Motion to Set Aside Default (Craddock .pdf)" : "Motion for Default Judgment (.pdf)"}
          </a>
          {!isDef ? (
            <div className="pick-row">
              <a className="chip chip-mini doc-link" href="/api/v2/library42/tx_10_military_status_affidavit/pdf" download>
                ⬇ SCRA Military Affidavit (.pdf)
              </a>
              <a className="chip chip-mini doc-link" href="/api/v2/library42/tx_09_cert_last_known_address/pdf" download>
                ⬇ Last Known Address Cert (.pdf)
              </a>
            </div>
          ) : null}
        </div>
      ) : null}

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
