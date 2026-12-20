import { describe, expect, it } from "vitest";

import { parseAuthConfig } from "./config";

const valid = {
  VITE_ENTRA_TENANT_ID: "00000000-0000-0000-0000-00000000aaaa",
  VITE_ENTRA_CLIENT_ID: "00000000-0000-0000-0000-00000000bbbb",
  VITE_ENTRA_API_SCOPE: "api://synthetic-api/access_as_user",
};

describe("parseAuthConfig", () => {
  it("builds the authority from the tenant ID", () => {
    expect(parseAuthConfig(valid)).toEqual({
      ok: true,
      config: {
        clientId: valid.VITE_ENTRA_CLIENT_ID,
        authority:
          "https://login.microsoftonline.com/00000000-0000-0000-0000-00000000aaaa",
        apiScope: valid.VITE_ENTRA_API_SCOPE,
      },
    });
  });

  it.each([
    ["VITE_ENTRA_TENANT_ID", undefined],
    ["VITE_ENTRA_TENANT_ID", "not-a-guid"],
    ["VITE_ENTRA_CLIENT_ID", ""],
    ["VITE_ENTRA_CLIENT_ID", 42],
    ["VITE_ENTRA_API_SCOPE", "   "],
  ])("rejects %s with the value %j and names the variable", (name, value) => {
    const result = parseAuthConfig({ ...valid, [name]: value });

    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.problems.join(" ")).toContain(name);
  });
});
