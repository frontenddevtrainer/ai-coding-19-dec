import { describe, expect, it } from "vitest";

import { authReducer, initialAuthState, type AuthState } from "./authState";

const user = { objectId: "synthetic-id", displayName: "Synthetic User", roles: [] };

describe("authReducer", () => {
  it("starts in the initializing state", () => {
    expect(initialAuthState).toEqual({ status: "initializing" });
  });

  it("goes to signed_out when no session is restored", () => {
    const next = authReducer(initialAuthState, {
      type: "session_restored",
      hasSession: false,
    });

    expect(next).toEqual({ status: "signed_out" });
  });

  it("loads the profile when a session is restored", () => {
    const next = authReducer(initialAuthState, {
      type: "session_restored",
      hasSession: true,
    });

    expect(next).toEqual({ status: "loading_profile" });
  });

  it("is signed in after the profile loads", () => {
    const next = authReducer(
      { status: "loading_profile" },
      { type: "profile_loaded", user },
    );

    expect(next).toEqual({ status: "signed_in", user });
  });

  it("ignores a late profile when the user already signed out", () => {
    const next = authReducer({ status: "signed_out" }, { type: "profile_loaded", user });

    expect(next).toEqual({ status: "signed_out" });
  });

  it("removes the user from the state on sign-out", () => {
    const signedIn: AuthState = { status: "signed_in", user };

    const next = authReducer(signedIn, { type: "signed_out" });

    expect(next).toEqual({ status: "signed_out" });
    expect(JSON.stringify(next)).not.toContain("Synthetic User");
  });

  it("keeps the failure reason and the error code", () => {
    const next = authReducer(
      { status: "loading_profile" },
      { type: "failed", reason: "profile", code: "InvalidResponseError" },
    );

    expect(next).toEqual({
      status: "failed",
      reason: "profile",
      code: "InvalidResponseError",
    });
  });
});
