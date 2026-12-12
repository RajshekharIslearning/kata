import { describe, expect, it } from "vitest";

import { formatMoney, multiplyPrice } from "./money";

describe("money helpers (TC-FE-043)", () => {
  it("formats decimal price strings with currency", () => {
    expect(formatMoney("1500.00")).toContain("1,500.00");
    expect(formatMoney("0.00")).toContain("0.00");
  });

  it("multiplies unit price decimal strings without floating-point drift", () => {
    expect(multiplyPrice("19.99", 3)).toBe("59.97");
    expect(multiplyPrice("1500.00", 2)).toBe("3000.00");
    expect(multiplyPrice("0.00", 5)).toBe("0.00");
  });
});
