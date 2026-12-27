export function isInvalidOptionalEmail(value: string, isValid: boolean): boolean {
  return value !== "" && !isValid;
}
