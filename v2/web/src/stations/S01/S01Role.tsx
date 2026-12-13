import { api } from "../../api";
import { PickList } from "../../input/primitives";
import { MAP } from "../../map";
import { useUi } from "../../store";

const ROLES = [
  { id: "plaintiff", label: "Plaintiff door", hint: "I am suing / will sue" },
  { id: "defendant", label: "Defendant door", hint: "I am being sued" },
];

const TIERS = [
  { id: "jp", label: "Justice Court", hint: "Small claims / debt up to $20,000 (TRCP Part V)" },
  { id: "county", label: "County Court at Law", hint: "Civil claims (typically up to $250,000)" },
  { id: "district", label: "District Court", hint: "General civil, injunctions, land title, or any amount over $500" },
];

/** Station 1 actions: three taps, zero typing. */
export function S01Role(props: { locked: boolean }) {
  const { caseData, setCase } = useUi();
  if (!caseData) return null;
  const save = async (body: Record<string, string>) => setCase(await api.saveS01(caseData.id, body));

  return (
    <div className="station-actions">
      <PickList
        label="1. Choose your entry door (or click a door in the lobby)"
        choices={ROLES}
        value={caseData.role}
        disabled={props.locked}
        onPick={(role) => save({ role })}
      />
      <PickList
        label="2. Which Texas court?"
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
