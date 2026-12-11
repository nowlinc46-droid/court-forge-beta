import { useEffect, useState, type ReactElement } from "react";
import { api, ApiError, type FactCard, type PartyCard, type S02Data } from "../../api";
import { ConfirmCard, DropZone } from "../../input/cards";
import { prettyDate } from "../../input/DateTap";
import { VoiceCapture } from "../../input/VoiceCapture";
import { useUi } from "../../store";

const SIDE_LABEL: Record<string, string> = {
  plaintiff: "Plaintiff",
  defendant: "Defendant",
  witness: "Witness",
  opposing_counsel: "Other side's lawyer",
};

const money = (n: number | null) =>
  n == null ? "" : n.toLocaleString("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 2 });

const CONTACT: { field: "address" | "phone" | "email"; label: string; prompt: string }[] = [
  { field: "address", label: "Mailing address", prompt: "Say your street, city, state, and ZIP." },
  { field: "phone", label: "Phone", prompt: "Say all 10 digits." },
  { field: "email", label: "Email", prompt: "Say it like: jane dot doe at gmail dot com." },
];

/** Station 2 actions: speak once, then tap ✓ / ✕. */
export function S02Story(props: { locked: boolean }) {
  const { caseData, bumpGate } = useUi();
  const [data, setData] = useState<S02Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (caseData) api.getS02(caseData.id).then(setData).catch(() => setErr("Could not load your story cards."));
  }, [caseData?.id]);

  if (!caseData) return null;
  const id = caseData.id;

  const run = async (fn: () => Promise<S02Data>) => {
    setErr("");
    setBusy(true);
    try {
      setData(await fn());
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  if (props.locked) return <p className="soon">This station unlocks after the Rotunda. Its lesson is open now.</p>;

  const parties = data?.parties ?? [];
  const facts = data?.facts ?? [];
  const me = parties.find((p) => p.is_user && p.side === caseData.role);
  const named = (side: string) => parties.some((p) => p.side === side && p.name);
  const factGroup = (kind: FactCard["kind"]) => facts.filter((f) => f.kind === kind);
  const pendingIn = <T extends { confirmed: boolean }>(cards: T[]) => cards.filter((c) => !c.confirmed);

  const confirmAll = (cards: (FactCard | PartyCard)[], isParty: boolean) =>
    run(async () => {
      let last = data!;
      for (const c of pendingIn(cards)) last = isParty ? await api.confirmParty(id, c.id) : await api.confirmFact(id, c.id);
      return last;
    });

  const partyCard = (p: PartyCard) => (
    <ConfirmCard
      key={p.id}
      title={p.name}
      sub={`${SIDE_LABEL[p.side]}${p.is_user ? " · you" : ""}`}
      confirmed={p.confirmed}
      editValue={p.name}
      onConfirm={(t) => run(() => api.confirmParty(id, p.id, t))}
      onReject={() => run(() => api.rejectParty(id, p.id))}
    />
  );

  const factCard = (f: FactCard) => (
    <ConfirmCard
      key={f.id}
      title={f.kind === "money" ? `${money(f.amount)} — ${f.text}` : f.text}
      sub={[f.occurred_on ? prettyDate(f.occurred_on) : f.kind === "event" ? "No date heard" : "", f.source === "doc" ? "from your papers" : ""]
        .filter(Boolean)
        .join(" · ")}
      quote={f.quote && f.quote !== f.text ? f.quote : undefined}
      confirmed={f.confirmed}
      editValue={f.text}
      onConfirm={(t) => run(() => api.confirmFact(id, f.id, t))}
      onReject={() => run(() => api.rejectFact(id, f.id))}
    />
  );

  const group = (title: string, cards: (FactCard | PartyCard)[], render: (c: never) => ReactElement, isParty = false) =>
    cards.length ? (
      <div className="group">
        <div className="group-head">
          <h4>{title}</h4>
          {pendingIn(cards).length > 1 ? (
            <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void confirmAll(cards, isParty)}>
              ✓ All look right
            </button>
          ) : null}
        </div>
        {cards.map((c) => render(c as never))}
      </div>
    ) : null;

  return (
    <div className="station-actions">
      <h4 className="step">1 · Tell your story</h4>
      <VoiceCapture
        long
        busy={busy}
        label="Tap the mic and tell what happened, in your own words."
        prompt="Who is involved, what happened, when, and how much money. Stop any time; you can add more later."
        submitLabel="✓ Read my story"
        onText={(t) => run(() => api.story(id, t))}
      />
      <DropZone
        busy={busy}
        label="…or drop the papers you were served"
        hint="PDF or text. The file also goes straight into your Evidence Vault."
        accept=".pdf,.txt,image/*"
        onFile={(f) => void run(() => api.document(id, f))}
      />
      {data?.run ? (
        <p className="run-badge">
          {data.run.status === "stored"
            ? `Saved to Vault locker ${data.run.vault_locker}. It will be read in the Vault.`
            : `Read ${data.run.provider === "gemini" ? "by Gemini" : "offline"} · ${data.run.added} cards found` +
              (data.run.pii_masked ? ` · ${data.run.pii_masked} private numbers hidden first` : "") +
              (data.run.vault_locker ? ` · filed in Vault locker ${data.run.vault_locker}` : "")}
        </p>
      ) : null}

      {facts.length || parties.length ? <h4 className="step">2 · Tap ✓ if right, ✕ if wrong</h4> : null}
      {group("People", parties.filter((p) => p.name), partyCard, true)}
      {(["plaintiff", "defendant"] as const)
        .filter((side) => (data?.story_runs ?? 0) > 0 && !named(side))
        .map((side) => (
          <VoiceCapture
            key={side}
            busy={busy}
            label={`Say the ${SIDE_LABEL[side]}'s full name${side === caseData.role ? " (that's you)" : ""}`}
            onText={(t) => run(() => api.addParty(id, side, t))}
          />
        ))}
      {group("What happened", factGroup("event"), factCard)}
      {group("Money", factGroup("money"), factCard)}
      {group("Evidence you mentioned", factGroup("evidence"), factCard)}

      <h4 className="step">3 · Your contact info</h4>
      <p className="hint">Texas requires it on every paper you sign (TRCP 57).</p>
      {CONTACT.map((c) =>
        me?.[c.field] ? (
          <div key={c.field} className="contact-row">
            <span>{c.label}</span>
            <b>{me[c.field]}</b>
            <button type="button" className="pencil" aria-label={`Change ${c.label}`} onClick={() => setData({ ...data!, parties: parties.map((p) => (p.id === me.id ? { ...p, [c.field]: "" } : p)) })}>
              ↺
            </button>
          </div>
        ) : (
          <VoiceCapture key={c.field} busy={busy} label={c.label} prompt={c.prompt} onText={(t) => run(() => api.contact(id, c.field, t))} />
        ),
      )}
      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
