export interface RedirectGuard {
  /** Return true one time. After that, return false until `reset` runs. */
  shouldRedirect(): boolean;
  reset(): void;
}

const GUARD_KEY = "talentmatch.silent_renewal_redirect";

type GuardStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;

export function createRedirectGuard(storage: GuardStorage): RedirectGuard {
  return {
    shouldRedirect() {
      // Redirect ke baad page reload hota hai, isliye flag storage mein rakhte hain.
      // Silent renewal dobara fail ho to loop nahi, error dikhate hain.
      if (storage.getItem(GUARD_KEY) != null) return false;
      storage.setItem(GUARD_KEY, "1");
      return true;
    },
    reset() {
      storage.removeItem(GUARD_KEY);
    },
  };
}
