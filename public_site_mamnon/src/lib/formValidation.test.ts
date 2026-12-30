import { describe, expect, it } from "vitest";
import { isInvalidOptionalEmail } from "./formValidation";

describe("optional email validation", () => {
  it("allows an empty optional email field", () => {
    expect(isInvalidOptionalEmail("", true)).toBe(false);
  });

  it("shows an error for a non-empty invalid email", () => {
    expect(isInvalidOptionalEmail("not-an-email", false)).toBe(true);
  });

  it("accepts a valid email", () => {
    expect(isInvalidOptionalEmail("user@example.com", true)).toBe(false);
  });
});
