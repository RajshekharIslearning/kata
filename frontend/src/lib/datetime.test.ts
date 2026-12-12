import { describe, expect, it } from "vitest";

import {
  formatEventDateTime,
  toLocalInputValue,
  toUtcIsoString,
} from "./datetime";

describe("datetime helpers (TC-FE-042)", () => {
  it("converts local datetime-local input to UTC ISO-8601 and back", () => {
    const localInput = "2030-06-15T10:30";
    const utcIso = toUtcIsoString(localInput);

    expect(utcIso.endsWith("Z")).toBe(true);
    expect(new Date(utcIso).toISOString()).toBe(utcIso);
    expect(toLocalInputValue(utcIso)).toBe(localInput);
  });

  it("formats UTC ISO timestamps for display", () => {
    const formatted = formatEventDateTime("2030-06-15T10:30:00Z");
    expect(formatted.length).toBeGreaterThan(0);
    expect(formatted).toContain("2030");
  });
});
