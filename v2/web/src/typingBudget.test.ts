/**
 * Minimal-typing standard, enforced at build time:
 * stations and input primitives may not render a required free-text field.
 * A text field is only allowed when its element carries data-optional-edit.
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((f) => {
    const p = join(dir, f);
    return statSync(p).isDirectory() ? walk(p) : p.endsWith(".tsx") ? [p] : [];
  });
}

const ROOTS = ["src/stations", "src/input"];
const TEXT_FIELD = /<(textarea|input)(?![^>]*type=["'](checkbox|radio|file|date|hidden|range)["'])[^>]*>/gs;

describe("typing budget", () => {
  it("no station renders a required free-text field", () => {
    const offenders: string[] = [];
    for (const root of ROOTS) {
      for (const file of walk(root)) {
        const src = readFileSync(file, "utf8");
        for (const m of src.matchAll(TEXT_FIELD)) {
          if (!m[0].includes("data-optional-edit")) offenders.push(`${file}: ${m[0].slice(0, 60)}`);
        }
      }
    }
    expect(offenders).toEqual([]);
  });
});
