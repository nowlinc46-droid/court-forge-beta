/**
 * The only input primitives stations may use (minimal-typing standard).
 * No free-text fields here. Optional text edits must live behind a pencil
 * button marked data-optional-edit (enforced by typingBudget.test.ts).
 */
import type { ReactNode } from "react";

export interface Choice {
  id: string;
  label: string;
  hint?: string;
}

export function PickList(props: {
  label: string;
  choices: Choice[];
  value?: string;
  onPick: (id: string) => void;
  disabled?: boolean;
}) {
  return (
    <fieldset className="pick" disabled={props.disabled}>
      <legend>{props.label}</legend>
      <div className="pick-row">
        {props.choices.map((c) => (
          <button
            key={c.id}
            type="button"
            className={"chip" + (props.value === c.id ? " chip-on" : "")}
            aria-pressed={props.value === c.id}
            onClick={() => props.onPick(c.id)}
          >
            <span>{c.label}</span>
            {c.hint ? <small>{c.hint}</small> : null}
          </button>
        ))}
      </div>
    </fieldset>
  );
}

export function TapButton(props: { onTap: () => void; children: ReactNode; tone?: "go" | "plain"; disabled?: boolean }) {
  return (
    <button
      type="button"
      className={"tap " + (props.tone === "go" ? "tap-go" : "tap-plain")}
      onClick={props.onTap}
      disabled={props.disabled}
    >
      {props.children}
    </button>
  );
}
