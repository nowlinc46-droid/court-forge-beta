import { useEffect, useState } from "react";
import { api, ApiError, type S07Data } from "../../api";
import { PickList } from "../../input/primitives";
import { useUi } from "../../store";

const HOUSEHOLDS = [
  { id: "1", label: "1 person" },
  { id: "2", label: "2 people" },
  { id: "3", label: "3 people" },
  { id: "4", label: "4 people" },
  { id: "5+", label: "5 or more" },
];

/** Station 7 actions: Court Costs Balance Scale (Pay fee vs. TRCP 145 Statement of Inability). */
export function S07Fees(props: { locked: boolean }) {
  const { caseData, bumpGate, setFeeBadge } = useUi();
  const [data, setData] = useState<S07Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const accept = (d: S07Data) => {
    setData(d);
    setFeeBadge(d.fee_path === "fee_waiver" ? "TRCP 145 Waiver" : d.fee_path === "pay_fee" ? "Standard Fee" : "");
  };

  useEffect(() => {
    if (caseData) api.getS07(caseData.id).then(accept).catch(() => setErr("Could not load court costs options."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">The Court Costs Scale unlocks after Station 6. Its lesson is open now.</p>;
  if (!data) return <p className="soon">Balancing court costs…</p>;

  const save = async (body: Parameters<typeof api.putS07>[1]) => {
    setErr("");
    setBusy(true);
    try {
      accept(await api.putS07(caseData.id, body));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="station-actions">
      <p className="hint">Estimated Texas fee: <b>{data.estimated_fee}</b></p>

      <PickList
        label="How will you handle court costs?"
        disabled={busy}
        value={data.fee_path}
        choices={[
          { id: "pay_fee", label: "Pay standard court costs", hint: "Paid through eFileTexas or the clerk" },
          { id: "fee_waiver", label: "Request a Fee Waiver (TRCP 145)", hint: "Statement of Inability to Afford Court Costs" },
        ]}
        onPick={(fee_path) => void save({ fee_path })}
      />

      {data.fee_path === "fee_waiver" ? (
        <div className="waiver-box">
          <h4 className="step">Tap every statement that applies to you:</h4>
          <div className="pick-row">
            <button
              type="button"
              className={"chip" + (data.waiver.public_benefits ? " chip-on" : "")}
              aria-pressed={data.waiver.public_benefits}
              disabled={busy}
              onClick={() => void save({ public_benefits: !data.waiver.public_benefits })}
            >
              <span>{data.waiver.public_benefits ? "✓ " : "+ "}I receive public benefits</span>
              <small>SNAP, Medicaid, SSI, TANF, WIC, or public housing</small>
            </button>
            <button
              type="button"
              className={"chip" + (data.waiver.legal_aid ? " chip-on" : "")}
              aria-pressed={data.waiver.legal_aid}
              disabled={busy}
              onClick={() => void save({ legal_aid: !data.waiver.legal_aid })}
            >
              <span>{data.waiver.legal_aid ? "✓ " : "+ "}Legal Aid / Pro Bono representation</span>
              <small>Screened for income eligibility</small>
            </button>
            <button
              type="button"
              className={"chip" + (data.waiver.unable_to_afford ? " chip-on" : "")}
              aria-pressed={data.waiver.unable_to_afford}
              disabled={busy}
              onClick={() => void save({ unable_to_afford: !data.waiver.unable_to_afford })}
            >
              <span>{data.waiver.unable_to_afford ? "✓ " : "+ "}Cannot afford court costs</span>
              <small>Paying fees would prevent paying basic living expenses</small>
            </button>
          </div>

          <PickList
            label="Household size"
            disabled={busy}
            value={data.waiver.household_size}
            choices={HOUSEHOLDS}
            onPick={(household_size) => void save({ household_size })}
          />

          {data.waiver_eligible ? (
            <a className="tap tap-go doc-link" href="/api/v2/library42/tx_04_statement_of_inability/pdf" download>
              ⬇ Download Statement of Inability (TRCP 145 Blank Fillable .pdf)
            </a>
          ) : null}
        </div>
      ) : null}

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
