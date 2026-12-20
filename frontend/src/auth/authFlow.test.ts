import { afterEach, describe, expect, it, vi } from "vitest";

import type { AuthClient } from "./authClient";
import {
  beginSignIn,
  beginSignOut,
  restoreAuth,
  safeErrorCode,
  UNKNOWN_ERROR_CODE,
  type Dispatch,
} from "./authFlow";
import type { AuthAction } from "./authState";

function recorder(): { dispatch: Dispatch; actions: AuthAction[] } {
  const actions: AuthAction[] = [];
  return { dispatch: (action) => void actions.push(action), actions };
}

function clientWith(overrides: Partial<AuthClient>): AuthClient {
  return {
    restoreSession: () => Promise.resolve(true),
    signIn: () => Promise.resolve(),
    signOut: () => Promise.resolve(),
    getAccessToken: () => Promise.resolve("synthetic-token"),
    ...overrides,
  };
}

class CodedError extends Error {
  constructor(
    message: string,
    readonly errorCode: string,
  ) {
    super(message);
  }
}

const signal = new AbortController().signal;

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("safeErrorCode", () => {
  it("uses the errorCode of a library error", () => {
    expect(safeErrorCode(new CodedError("secret-token-text", "timed_out"))).toBe(
      "timed_out",
    );
  });

  it("uses the name of a plain error and never its message", () => {
    const code = safeErrorCode(new TypeError("Bearer synthetic-token-text"));

    expect(code).toBe("TypeError");
    expect(code).not.toContain("synthetic-token-text");
  });

  it.each([["a string"], [null], [undefined], [42]])(
    "gives the unknown code for a thrown %s",
    (thrown) => {
      expect(safeErrorCode(thrown)).toBe(UNKNOWN_ERROR_CODE);
    },
  );

  it("does not copy a code that has unsafe characters", () => {
    expect(safeErrorCode(new CodedError("x", "Bearer abc.def"))).toBe("Error");
  });
});

describe("restoreAuth", () => {
  it("reports a failed session restore as a sign-in failure with a code", async () => {
    const { dispatch, actions } = recorder();
    const client = clientWith({
      restoreSession: () => Promise.reject(new CodedError("m", "timed_out")),
    });

    await restoreAuth(client, signal, dispatch);

    expect(actions).toEqual([{ type: "failed", reason: "sign_in", code: "timed_out" }]);
  });

  it("reports a failed token request as a sign-in failure, not a profile failure", async () => {
    const { dispatch, actions } = recorder();
    const client = clientWith({
      getAccessToken: () => Promise.reject(new CodedError("m", "no_account_error")),
    });

    await restoreAuth(client, signal, dispatch);

    expect(actions).toEqual([
      { type: "session_restored", hasSession: true },
      { type: "failed", reason: "sign_in", code: "no_account_error" },
    ]);
  });

  it("reports a bad profile response as a profile failure", async () => {
    vi.stubGlobal("fetch", () => Promise.resolve(new Response("{}", { status: 500 })));
    const { dispatch, actions } = recorder();

    await restoreAuth(clientWith({}), signal, dispatch);

    expect(actions).toEqual([
      { type: "session_restored", hasSession: true },
      { type: "failed", reason: "profile", code: "InvalidResponseError" },
    ]);
  });

  it("loads the profile after a restored session", async () => {
    const body = { object_id: "synthetic-id", display_name: "Synthetic User", roles: [] };
    vi.stubGlobal("fetch", () => Promise.resolve(Response.json(body)));
    const { dispatch, actions } = recorder();

    await restoreAuth(clientWith({}), signal, dispatch);

    expect(actions.at(-1)).toEqual({
      type: "profile_loaded",
      user: { objectId: "synthetic-id", displayName: "Synthetic User", roles: [] },
    });
  });

  it("stops after session_restored when there is no session", async () => {
    const { dispatch, actions } = recorder();
    const client = clientWith({ restoreSession: () => Promise.resolve(false) });

    await restoreAuth(client, signal, dispatch);

    expect(actions).toEqual([{ type: "session_restored", hasSession: false }]);
  });

  it("reports nothing when the component is gone", async () => {
    const controller = new AbortController();
    controller.abort();
    const { dispatch, actions } = recorder();
    const client = clientWith({
      getAccessToken: () => Promise.reject(new Error("late failure")),
    });

    await restoreAuth(client, controller.signal, dispatch);

    expect(actions).toEqual([{ type: "session_restored", hasSession: true }]);
  });
});

describe("beginSignIn", () => {
  it("reports a failed sign-in with a code", async () => {
    const { dispatch, actions } = recorder();
    const client = clientWith({
      signIn: () => Promise.reject(new CodedError("m", "user_cancelled")),
    });

    await beginSignIn(client, dispatch);

    expect(actions).toEqual([
      { type: "failed", reason: "sign_in", code: "user_cancelled" },
    ]);
  });

  it("reports nothing when the redirect starts", async () => {
    const { dispatch, actions } = recorder();

    await beginSignIn(clientWith({}), dispatch);

    expect(actions).toEqual([]);
  });
});

describe("beginSignOut", () => {
  it("clears the screen first and reports a failed sign-out as its own reason", async () => {
    const { dispatch, actions } = recorder();
    const client = clientWith({ signOut: () => Promise.reject(new TypeError("m")) });

    await beginSignOut(client, dispatch);

    expect(actions).toEqual([
      { type: "signed_out" },
      { type: "failed", reason: "sign_out", code: "TypeError" },
    ]);
  });
});
