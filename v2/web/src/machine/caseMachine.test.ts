import { describe, expect, it } from "vitest";
import { createActor } from "xstate";
import { MAP } from "../map";
import { caseMachine } from "./caseMachine";

const start = () => {
  const a = createActor(caseMachine);
  a.start();
  return a;
};
const at = (a: ReturnType<typeof start>) => a.getSnapshot().value;

describe("caseMachine (1-to-1 map)", () => {
  it("has exactly one state per station plus CLOSED", () => {
    const states = Object.keys(caseMachine.config.states ?? {});
    expect(states).toEqual([...MAP.stations.map((s) => s.id), "CLOSED"]);
  });

  it("will not move without a passed gate", () => {
    const a = start();
    a.send({ type: "SET_POSTURE", posture: "pre_suit" });
    a.send({ type: "NEXT" });
    expect(at(a)).toBe("S01");
    a.send({ type: "GATE", passed: true });
    a.send({ type: "NEXT" });
    expect(at(a)).toBe("S02");
    a.send({ type: "NEXT" }); // gate resets on arrival
    expect(at(a)).toBe("S02");
  });

  it("fast-forwards by posture from the Rotunda", () => {
    const a = start();
    a.send({ type: "SET_POSTURE", posture: "answered" });
    a.send({ type: "GATE", passed: true });
    a.send({ type: "NEXT" });
    expect(at(a)).toBe("S11");
  });

  it("requires a branch choice at service, default, and dispositive stations", () => {
    const a = start();
    a.send({ type: "SYNC", station: "S09" });
    a.send({ type: "GATE", passed: true });
    a.send({ type: "NEXT" });
    expect(at(a)).toBe("S09");
    a.send({ type: "BRANCH", event: "ANSWER_MISSED" });
    expect(at(a)).toBe("S10");
    a.send({ type: "SYNC", station: "S12" });
    a.send({ type: "GATE", passed: true });
    a.send({ type: "BRANCH", event: "SETTLED" });
    expect(at(a)).toBe("CLOSED");
  });

  it("mirrors the server with SYNC", () => {
    const a = start();
    a.send({ type: "SYNC", station: "S07" });
    expect(at(a)).toBe("S07");
  });
});
