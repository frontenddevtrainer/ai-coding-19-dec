import { ROLES, type Role, type UserProfile } from "../auth/authState";

export class InvalidResponseError extends Error {
  constructor(message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "InvalidResponseError";
  }
}

export function bearerHeaders(accessToken: string): Record<string, string> {
  return { Authorization: `Bearer ${accessToken}` };
}

function isRole(value: unknown): value is Role {
  return ROLES.some((role) => role === value);
}

function parseRoles(value: unknown): readonly Role[] {
  if (!Array.isArray(value) || !value.every(isRole)) {
    throw new InvalidResponseError("GET /api/me has bad roles.");
  }
  return value;
}

// JS-17 deviation: schema library (Zod) ki jagah haath se likhe type guards.
// Reason: abhi koi nayi dependency nahi (U-08). Reviewer ne Zod ko baad ki dependency maana hai.
// Response `unknown` rehta hai jab tak yeh checks pass na ho.
export function parseMe(body: unknown): UserProfile {
  if (typeof body !== "object" || body === null) {
    throw new InvalidResponseError("GET /api/me did not return an object.");
  }
  const objectId = "object_id" in body ? body.object_id : undefined;
  const displayName = "display_name" in body ? body.display_name : null;
  if (typeof objectId !== "string" || objectId === "") {
    throw new InvalidResponseError("GET /api/me has no object_id.");
  }
  if (displayName !== null && typeof displayName !== "string") {
    throw new InvalidResponseError("GET /api/me has a bad display_name.");
  }
  const roles = parseRoles("roles" in body ? body.roles : undefined);
  return { objectId, displayName, roles };
}

export async function fetchMe(
  accessToken: string,
  signal: AbortSignal,
): Promise<UserProfile> {
  const response = await fetch("/api/me", {
    headers: bearerHeaders(accessToken),
    signal,
  });
  if (!response.ok) {
    throw new InvalidResponseError(`GET /api/me answered ${String(response.status)}.`);
  }
  return parseMe(await response.json());
}
