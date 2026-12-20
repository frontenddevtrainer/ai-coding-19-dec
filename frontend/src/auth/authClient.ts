/**
 * The only way the app talks to the identity provider.
 * The rest of the app and the tests never import MSAL (see msalAuthClient.ts).
 */
export interface AuthClient {
  /** Finish a sign-in redirect if there is one. Return true when a session exists. */
  restoreSession(): Promise<boolean>;
  /** Start the sign-in. The browser leaves the page. */
  signIn(): Promise<void>;
  /** Clear the local session, then end the session at the identity provider. */
  signOut(): Promise<void>;
  /** Return an access token for the API. Refresh it if needed. */
  getAccessToken(): Promise<string>;
}
