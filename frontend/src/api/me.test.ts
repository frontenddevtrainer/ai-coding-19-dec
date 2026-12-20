import { describe, expect, it } from "vitest";

import { bearerHeaders, InvalidResponseError, parseMe } from "./me";

describe("bearerHeaders", () => {
  it("puts the access token in the Authorization header", () => {
    expect(bearerHeaders("synthetic-token")).toEqual({
      Authorization: "Bearer synthetic-token",
    });
  });
});

describe("parseMe", () => {
  it("reads the object ID and the display name", () => {
    expect(
      parseMe({
        object_id: "synthetic-id",
        display_name: "Synthetic User",
        roles: ["recruiter", "hr_admin"],
      }),
    ).toEqual({
      objectId: "synthetic-id",
      displayName: "Synthetic User",
      roles: ["recruiter", "hr_admin"],
    });
  });

  it("accepts a missing display name", () => {
    expect(
      parseMe({ object_id: "synthetic-id", display_name: null, roles: [] }).displayName,
    ).toBeNull();
  });

  it("accepts a user without roles", () => {
    expect(
      parseMe({ object_id: "synthetic-id", display_name: null, roles: [] }).roles,
    ).toEqual([]);
  });

  it.each([
    null,
    "text",
    7,
    {},
    { object_id: "" },
    { object_id: 5 },
    { object_id: "x", display_name: 3, roles: [] },
    { object_id: "x", display_name: null },
    { object_id: "x", display_name: null, roles: "recruiter" },
    { object_id: "x", display_name: null, roles: ["admin"] },
    { object_id: "x", display_name: null, roles: [1] },
  ])("rejects the body %j", (body) => {
    expect(() => parseMe(body)).toThrow(InvalidResponseError);
  });
});
