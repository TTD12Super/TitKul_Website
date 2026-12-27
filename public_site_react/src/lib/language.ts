import { cookies } from "next/headers";

export type PublicLanguage = "vi" | "en";

export async function getPublicLanguage(): Promise<PublicLanguage> {
  const value = (await cookies()).get("titkul_lang")?.value;
  return value === "en" ? "en" : "vi";
}
