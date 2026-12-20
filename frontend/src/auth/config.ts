export interface AuthConfig {
  readonly clientId: string;
  readonly authority: string;
  readonly apiScope: string;
}

export type AuthConfigResult =
  | { readonly ok: true; readonly config: AuthConfig }
  | { readonly ok: false; readonly problems: readonly string[] };

const GUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export const ENV_TENANT_ID = "VITE_ENTRA_TENANT_ID";
export const ENV_CLIENT_ID = "VITE_ENTRA_CLIENT_ID";
export const ENV_API_SCOPE = "VITE_ENTRA_API_SCOPE";

function readText(env: Readonly<Record<string, unknown>>, name: string): string {
  const value = env[name];
  return typeof value === "string" ? value.trim() : "";
}

/**
 * Build-time values arrive as `unknown` (JS-17), so each one is checked here.
 * Tenant and client IDs are public values. They are not secrets.
 */
export function parseAuthConfig(
  env: Readonly<Record<string, unknown>>,
): AuthConfigResult {
  const tenantId = readText(env, ENV_TENANT_ID);
  const clientId = readText(env, ENV_CLIENT_ID);
  const apiScope = readText(env, ENV_API_SCOPE);

  const problems: string[] = [];
  if (!GUID.test(tenantId)) problems.push(`${ENV_TENANT_ID} must be a GUID.`);
  if (!GUID.test(clientId)) problems.push(`${ENV_CLIENT_ID} must be a GUID.`);
  if (apiScope === "") problems.push(`${ENV_API_SCOPE} must not be empty.`);
  if (problems.length > 0) return { ok: false, problems };

  return {
    ok: true,
    config: {
      clientId,
      authority: `https://login.microsoftonline.com/${tenantId}`,
      apiScope,
    },
  };
}
