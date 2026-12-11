/**
 * The 1-to-1 courthouse map as an XState machine.
 * Generated from shared/stations.json so the web app and server can never drift.
 * The server is the authority: the UI calls the API, then sends SYNC to mirror the result.
 * Client guards exist so buttons only enable when a move is legal.
 */
import { assign, setup } from "xstate";
import { CLOSED, MAP } from "../map";

export interface CaseCtx {
  gatePassed: boolean;
  posture: string;
}

export type CaseEvent =
  | { type: "NEXT" }
  | { type: "BRANCH"; event: string }
  | { type: "GATE"; passed: boolean }
  | { type: "SET_POSTURE"; posture: string }
  | { type: "SYNC"; station: string };

type StateNode = {
  on: Record<string, unknown>;
  type?: "final";
};

function buildStates(): Record<string, StateNode> {
  const states: Record<string, StateNode> = {};
  for (const s of MAP.stations) {
    const on: Record<string, unknown> = {};
    const branches = MAP.branches[s.id] ?? [];
    const nexts = MAP.transitions[s.id] ?? [];
    if (s.id === "S01") {
      on.NEXT = MAP.postures.map((p) => ({
        target: p.jumpTo,
        guard: { type: "postureIs", params: { posture: p.id } },
        actions: "resetGate",
      }));
    } else if (branches.length) {
      on.BRANCH = branches.map((b) => ({
        target: b.to,
        guard: { type: "branchIs", params: { event: b.event } },
        actions: "resetGate",
      }));
    } else if (nexts.length) {
      on.NEXT = { target: nexts[0], guard: "gatePassed", actions: "resetGate" };
    }
    states[s.id] = nexts.length ? { on } : { on, type: "final" };
  }
  states[CLOSED] = { on: {}, type: "final" };
  return states;
}

const syncTargets = [...MAP.stations.map((s) => s.id), CLOSED].map((id) => ({
  target: `.${id}`,
  guard: { type: "syncIs", params: { station: id } },
  actions: "resetGate",
}));

export const caseMachine = setup({
  types: {} as { context: CaseCtx; events: CaseEvent },
  guards: {
    gatePassed: ({ context }) => context.gatePassed,
    postureIs: ({ context }, params: { posture: string }) => context.gatePassed && context.posture === params.posture,
    branchIs: ({ context, event }, params: { event: string }) =>
      context.gatePassed && event.type === "BRANCH" && event.event === params.event,
    syncIs: ({ event }, params: { station: string }) => event.type === "SYNC" && event.station === params.station,
  },
  actions: {
    resetGate: assign({ gatePassed: false }),
  },
}).createMachine({
  id: "case",
  initial: "S01",
  context: { gatePassed: false, posture: "" },
  on: {
    GATE: { actions: assign({ gatePassed: ({ event }) => (event.type === "GATE" ? event.passed : false) }) },
    SET_POSTURE: { actions: assign({ posture: ({ event }) => (event.type === "SET_POSTURE" ? event.posture : "") }) },
    SYNC: syncTargets as never,
  },
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  states: buildStates() as any,
});
