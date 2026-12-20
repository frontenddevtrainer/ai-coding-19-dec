import { describe, expect, it } from "vitest";

import { createRedirectGuard } from "./redirectGuard";

function memoryStorage(): Pick<Storage, "getItem" | "setItem" | "removeItem"> {
  const values = new Map<string, string>();
  return {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => void values.set(key, value),
    removeItem: (key) => void values.delete(key),
  };
}

describe("createRedirectGuard", () => {
  it("allows one redirect, then blocks the next one", () => {
    const guard = createRedirectGuard(memoryStorage());

    expect([guard.shouldRedirect(), guard.shouldRedirect()]).toEqual([true, false]);
  });

  it("allows a redirect again after reset", () => {
    const guard = createRedirectGuard(memoryStorage());
    guard.shouldRedirect();

    guard.reset();

    expect(guard.shouldRedirect()).toBe(true);
  });

  it("keeps the block when the page reloads with the same storage", () => {
    const storage = memoryStorage();
    createRedirectGuard(storage).shouldRedirect();

    expect(createRedirectGuard(storage).shouldRedirect()).toBe(false);
  });
});
