import { useCallback, useEffect, useReducer } from "react";

import type { AuthClient } from "./authClient";
import { beginSignIn, beginSignOut, restoreAuth } from "./authFlow";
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
    void restoreAuth(client, controller.signal, dispatch);
    return () => {
      controller.abort();
    };
  }, [client]);

  const signIn = useCallback(() => {
    void beginSignIn(client, dispatch);
  }, [client]);

  const signOut = useCallback(() => {
    void beginSignOut(client, dispatch);
  }, [client]);

  return { state, signIn, signOut };
}
