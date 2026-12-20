import { useCallback, useEffect, useReducer } from "react";

import { fetchMe } from "../api/me";
import type { AuthClient } from "./authClient";
import { authReducer, initialAuthState, type AuthState } from "./authState";

export interface UseAuth {
  readonly state: AuthState;
  readonly signIn: () => void;
  readonly signOut: () => void;
}

export function useAuth(client: AuthClient): UseAuth {
  const [state, dispatch] = useReducer(authReducer, initialAuthState);

  useEffect(() => {
    // JS-14: unmount par fetch cancel hota hai.
    const controller = new AbortController();
    async function restore(): Promise<void> {
      try {
        const hasSession = await client.restoreSession();
        dispatch({ type: "session_restored", hasSession });
        if (!hasSession) return;
        const user = await fetchMe(await client.getAccessToken(), controller.signal);
        dispatch({ type: "profile_loaded", user });
      } catch {
        if (controller.signal.aborted) return;
        dispatch({ type: "failed", reason: "profile" });
      }
    }
    void restore();
    return () => {
      controller.abort();
    };
  }, [client]);

  const signIn = useCallback(() => {
    client.signIn().catch(() => {
      dispatch({ type: "failed", reason: "sign_in" });
    });
  }, [client]);

  const signOut = useCallback(() => {
    // Pehle UI saaf, phir identity provider ko redirect.
    dispatch({ type: "signed_out" });
    client.signOut().catch(() => {
      dispatch({ type: "failed", reason: "sign_in" });
    });
  }, [client]);

  return { state, signIn, signOut };
}
