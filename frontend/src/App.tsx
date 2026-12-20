import type { AuthClient } from "./auth/authClient";
import type { AuthState, FailureReason } from "./auth/authState";
import { useAuth } from "./auth/useAuth";

const FAILURE_TEXT: Readonly<Record<FailureReason, string>> = {
  configuration: "Sign-in is not set up. Tell the support team.",
  sign_in: "Sign-in did not work. Try again.",
  sign_out: "Sign-out did not work. Close this browser tab to end the session.",
  profile: "The system could not load your profile. Sign in again.",
};

interface AuthViewProps {
  readonly state: AuthState;
  readonly onSignIn: () => void;
  readonly onSignOut: () => void;
}

export function AuthView({ state, onSignIn, onSignOut }: AuthViewProps) {
  switch (state.status) {
    case "initializing":
    case "loading_profile":
      return <p>Loading…</p>;
    case "signed_out":
      return (
        <button type="button" onClick={onSignIn}>
          Sign in with your Trust account
        </button>
      );
    case "signed_in":
      return (
        <>
          <p>Signed in as {state.user.displayName ?? "an unnamed user"}.</p>
          <p>
            Roles: {state.user.roles.length === 0 ? "none" : state.user.roles.join(", ")}
          </p>
          <button type="button" onClick={onSignOut}>
            Sign out
          </button>
        </>
      );
    case "failed":
      return (
        <>
          <p role="alert">{FAILURE_TEXT[state.reason]}</p>
          <p>Error code: {state.code}</p>
          {state.reason === "configuration" ? null : (
            <button type="button" onClick={onSignIn}>
              Sign in with your Trust account
            </button>
          )}
        </>
      );
  }
}

function Page({ children }: { readonly children: React.ReactNode }) {
  return (
    <main>
      <h1>TalentMatch</h1>
      <p>AI-assisted shortlisting for NHS recruitment.</p>
      {children}
    </main>
  );
}

export function App({ authClient }: { readonly authClient: AuthClient }) {
  const { state, signIn, signOut } = useAuth(authClient);
  return (
    <Page>
      <AuthView state={state} onSignIn={signIn} onSignOut={signOut} />
    </Page>
  );
}

export function ConfigurationProblem() {
  return (
    <Page>
      <AuthView
        state={{
          status: "failed",
          reason: "configuration",
          code: "configuration_missing",
        }}
        onSignIn={() => undefined}
        onSignOut={() => undefined}
      />
    </Page>
  );
}
