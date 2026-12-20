import { fetchMe } from "../api/me";
import type { AuthClient } from "./authClient";
import type { AuthAction } from "./authState";

export type Dispatch = (action: AuthAction) => void;

export const UNKNOWN_ERROR_CODE = "unknown_error";
const CODE_PATTERN = /^[A-Za-z][A-Za-z0-9_]{0,63}$/;

function isSafeCode(value: unknown): value is string {
  return typeof value === "string" && CODE_PATTERN.test(value);
}

/**
 * Return a short code for an error. The code never has the message, because a
 * message can contain token data.
 */
export function safeErrorCode(err: unknown): string {
  if (typeof err === "object" && err !== null) {
    // MSAL errors ka `errorCode` hota hai, jaise "timed_out".
    const errorCode: unknown = "errorCode" in err ? err.errorCode : undefined;
    if (isSafeCode(errorCode)) return errorCode;
    const name: unknown = "name" in err ? err.name : undefined;
    if (isSafeCode(name)) return name;
  }
  return UNKNOWN_ERROR_CODE;
}

/** Restore the session, then load the profile. Each failure has its own reason. */
export async function restoreAuth(
  client: AuthClient,
  signal: AbortSignal,
  dispatch: Dispatch,
): Promise<void> {
  let accessToken: string;
  try {
    const hasSession = await client.restoreSession();
    dispatch({ type: "session_restored", hasSession });
    if (!hasSession) return;
    accessToken = await client.getAccessToken();
  } catch (err: unknown) {
    if (signal.aborted) return;
    dispatch({ type: "failed", reason: "sign_in", code: safeErrorCode(err) });
    return;
  }
  try {
    const user = await fetchMe(accessToken, signal);
    dispatch({ type: "profile_loaded", user });
  } catch (err: unknown) {
    if (signal.aborted) return;
    dispatch({ type: "failed", reason: "profile", code: safeErrorCode(err) });
  }
}

export async function beginSignIn(client: AuthClient, dispatch: Dispatch): Promise<void> {
  try {
    await client.signIn();
  } catch (err: unknown) {
    dispatch({ type: "failed", reason: "sign_in", code: safeErrorCode(err) });
  }
}

export async function beginSignOut(
  client: AuthClient,
  dispatch: Dispatch,
): Promise<void> {
  // Pehle UI saaf, phir identity provider ko redirect.
  dispatch({ type: "signed_out" });
  try {
    await client.signOut();
  } catch (err: unknown) {
    dispatch({ type: "failed", reason: "sign_out", code: safeErrorCode(err) });
  }
}
