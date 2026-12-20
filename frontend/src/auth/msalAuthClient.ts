import {
  InteractionRequiredAuthError,
  PublicClientApplication,
  type AccountInfo,
} from "@azure/msal-browser";

import type { AuthClient } from "./authClient";
import type { AuthConfig } from "./config";

export class NoSessionError extends Error {
  constructor() {
    super("There is no signed-in account.");
    this.name = "NoSessionError";
  }
}

export function createMsalAuthClient(config: AuthConfig): AuthClient {
  const msal = new PublicClientApplication({
    auth: {
      clientId: config.clientId,
      authority: config.authority,
      redirectUri: window.location.origin,
      postLogoutRedirectUri: window.location.origin,
    },
    // sessionStorage: tab band hote hi token cache khatam.
    cache: { cacheLocation: "sessionStorage" },
  });
  const scopes = [config.apiScope];
  let initialized: Promise<void> | null = null;

  function ready(): Promise<void> {
    initialized ??= msal.initialize();
    return initialized;
  }

  function activeAccount(): AccountInfo | null {
    return msal.getActiveAccount() ?? msal.getAllAccounts()[0] ?? null;
  }

  return {
    async restoreSession() {
      await ready();
      const result = await msal.handleRedirectPromise();
      if (result?.account != null) msal.setActiveAccount(result.account);
      const account = activeAccount();
      if (account != null) msal.setActiveAccount(account);
      return account != null;
    },

    async signIn() {
      await ready();
      // Authorization code flow with PKCE: msal-browser v5 mein yahi default hai.
      await msal.loginRedirect({ scopes });
    },

    async signOut() {
      await ready();
      // logoutRedirect pehle local cache saaf karta hai, phir Entra session band karta hai.
      await msal.logoutRedirect({ account: activeAccount() });
    },

    async getAccessToken() {
      await ready();
      const account = activeAccount();
      if (account == null) throw new NoSessionError();
      try {
        const result = await msal.acquireTokenSilent({ scopes, account });
        return result.accessToken;
      } catch (err: unknown) {
        if (!(err instanceof InteractionRequiredAuthError)) throw err;
        await msal.acquireTokenRedirect({ scopes, account });
        // Redirect ke baad page chhod deta hai; yeh line sirf type ke liye hai.
        throw err;
      }
    },
  };
}
