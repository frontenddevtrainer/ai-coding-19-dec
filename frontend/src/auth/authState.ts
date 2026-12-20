export const ROLES = ["recruiter", "hiring_manager", "hr_admin", "ig_auditor"] as const;

export type Role = (typeof ROLES)[number];

export interface UserProfile {
  readonly objectId: string;
  readonly displayName: string | null;
  // Sirf dikhane ke liye. Access ka faisla API karta hai.
  readonly roles: readonly Role[];
}

export type FailureReason = "configuration" | "sign_in" | "sign_out" | "profile";

// JS-12: ek hi state ek samay par, impossible combination compile nahi hoti.
export type AuthState =
  | { readonly status: "initializing" }
  | { readonly status: "signed_out" }
  | { readonly status: "loading_profile" }
  | { readonly status: "signed_in"; readonly user: UserProfile }
  | {
      readonly status: "failed";
      readonly reason: FailureReason;
      // Safe code for support. Token ya message ka text kabhi nahi.
      readonly code: string;
    };

export type AuthAction =
  | { readonly type: "session_restored"; readonly hasSession: boolean }
  | { readonly type: "profile_loaded"; readonly user: UserProfile }
  | { readonly type: "failed"; readonly reason: FailureReason; readonly code: string }
  | { readonly type: "signed_out" };

export const initialAuthState: AuthState = { status: "initializing" };

export function authReducer(state: AuthState, action: AuthAction): AuthState {
  switch (action.type) {
    case "session_restored":
      if (state.status !== "initializing") return state;
      return action.hasSession ? { status: "loading_profile" } : { status: "signed_out" };
    case "profile_loaded":
      if (state.status !== "loading_profile") return state;
      return { status: "signed_in", user: action.user };
    case "failed":
      return { status: "failed", reason: action.reason, code: action.code };
    case "signed_out":
      return { status: "signed_out" };
  }
}
