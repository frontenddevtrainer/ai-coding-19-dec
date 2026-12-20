import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { App, AuthView } from "./App";
import type { AuthClient } from "./auth/authClient";

const noop = () => undefined;

const idleClient: AuthClient = {
  restoreSession: () => new Promise<boolean>(() => undefined),
  signIn: () => Promise.resolve(),
  signOut: () => Promise.resolve(),
  getAccessToken: () => Promise.resolve("synthetic-token"),
};

describe("App", () => {
  it("shows the product name as the main page heading", () => {
    const html = renderToStaticMarkup(<App authClient={idleClient} />);

    expect(html).toContain("<h1>TalentMatch</h1>");
  });
});

describe("AuthView", () => {
  it("offers sign-in to a signed-out user", () => {
    const html = renderToStaticMarkup(
      <AuthView state={{ status: "signed_out" }} onSignIn={noop} onSignOut={noop} />,
    );

    expect(html).toContain("Sign in with your Trust account");
    expect(html).not.toContain("Sign out");
  });

  it("shows the name from the API and a sign-out button to a signed-in user", () => {
    const html = renderToStaticMarkup(
      <AuthView
        state={{
          status: "signed_in",
          user: {
            objectId: "synthetic-id",
            displayName: "Synthetic User",
            roles: [],
          },
        }}
        onSignIn={noop}
        onSignOut={noop}
      />,
    );

    expect(html).toContain("Synthetic User");
    expect(html).toContain("Sign out");
  });

  it("shows the roles of a signed-in user", () => {
    const html = renderToStaticMarkup(
      <AuthView
        state={{
          status: "signed_in",
          user: {
            objectId: "synthetic-id",
            displayName: "Synthetic User",
            roles: ["recruiter", "ig_auditor"],
          },
        }}
        onSignIn={noop}
        onSignOut={noop}
      />,
    );

    expect(html).toContain("Roles: recruiter, ig_auditor");
  });

  it("says none when the user has no roles", () => {
    const html = renderToStaticMarkup(
      <AuthView
        state={{
          status: "signed_in",
          user: { objectId: "synthetic-id", displayName: null, roles: [] },
        }}
        onSignIn={noop}
        onSignOut={noop}
      />,
    );

    expect(html).toContain("Roles: none");
  });

  it("does not offer sign-in when the configuration is wrong", () => {
    const html = renderToStaticMarkup(
      <AuthView
        state={{ status: "failed", reason: "configuration" }}
        onSignIn={noop}
        onSignOut={noop}
      />,
    );

    expect(html).toContain("not set up");
    expect(html).not.toContain("<button");
  });
});
