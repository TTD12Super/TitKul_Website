import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { PRESCHOOL_BACKGROUNDS } from "./backgroundMap";
import { MASCOT_REGISTRY } from "./mascotRegistry";
import {
  PRESCHOOL_PRODUCTS,
  PRESCHOOL_STAKEHOLDER_BENEFITS,
} from "./preschoolCatalog";

describe("TITKUL Mầm non Design System & Asset Integrity", () => {
  it("maps all 7 backgrounds across sky -> ground -> underground realms and verifies WebP files exist", () => {
    const entries = Object.values(PRESCHOOL_BACKGROUNDS);
    expect(entries).toHaveLength(7);

    const realms = new Set(entries.map((e) => e.realm));
    expect(realms).toEqual(new Set(["sky", "ground", "underground"]));

    // Performance rule (Section 4.3 & 17): only BG 01 is eager above-the-fold!
    const eagerKeys = entries.filter((e) => e.eager).map((e) => e.key);
    expect(eagerKeys).toEqual(["bg01_sky_hero"]);

    const publicDir = path.resolve(__dirname, "../../public");
    for (const bg of entries) {
      const absFile = path.join(publicDir, bg.src.replace(/^\//, ""));
      expect(fs.existsSync(absFile)).toBe(true);
      expect(fs.statSync(absFile).size).toBeGreaterThan(10_000);
    }
  });

  it("registers all 13 storybook mascots across all 3 nature realms", () => {
    const mascots = Object.values(MASCOT_REGISTRY);
    expect(mascots).toHaveLength(13);
    expect(mascots.some((m) => m.realm === "sky")).toBe(true);
    expect(mascots.some((m) => m.realm === "ground")).toBe(true);
    expect(mascots.some((m) => m.realm === "underground")).toBe(true);
  });

  it("prioritizes Website Mầm non & Zalo MiniApp", () => {
    expect(PRESCHOOL_PRODUCTS[0].key).toBe("website");
    expect(PRESCHOOL_PRODUCTS[1].key).toBe("miniapp");
    expect(PRESCHOOL_STAKEHOLDER_BENEFITS).toHaveLength(3);
  });
});
