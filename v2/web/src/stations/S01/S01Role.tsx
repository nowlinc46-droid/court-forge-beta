import { api } from "../../api";
import { PickList } from "../../input/primitives";
import { MAP } from "../../map";
import { useUi } from "../../store";

const ROLES = [
  { id: "plaintiff", label: "Plaintiff bench", hint: "I am suing / will sue" },
  { id: "defendant", label: "Defendant bench", hint: "I am being sued" },
];

const TIERS = [
  { id: "jp", label: "Up to $20,000", hint: "Justice Court" },
  { id: "county", label: "$20,000 – $250,000", hint: "County Court at Law" },
  { id: "district", label: "Over $250,000", hint: "District Court" },
];

/** Station 1 actions: three taps, zero typing. */
export function S01Role(props: { locked: boolean }) {
  const { caseData, setCase } = useUi();
  if (!caseData) return null;
  const save = async (body: Record<string, string>) => setCase(await api.saveS01(caseData.id, body));

  return (
    <div className="station-actions">
      <PickList
        label="1. Take your seat"
        choices={ROLES}
        value={caseData.role}
        disabled={props.locked}
        onPick={(role) => save({ role })}
      />
      <PickList
        label="2. How much is the case about?"
        choices={TIERS}
        value={caseData.court_tier}
        disabled={props.locked}
        onPick={(court_tier) => save({ court_tier })}
      />
      <PickList
        label="3. Where does your case stand today?"
        choices={MAP.postures.map((p) => ({ id: p.id, label: p.label }))}
        value={caseData.posture}
        disabled={props.locked}
        onPick={(posture) => save({ posture })}
      />
    </div>
  );
}
