import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App, ConfigurationProblem } from "./App";
import { parseAuthConfig } from "./auth/config";
import { createMsalAuthClient } from "./auth/msalAuthClient";

const rootElement = document.getElementById("root");
if (rootElement == null) {
  throw new Error("index.html has no element with id 'root'.");
}

const authConfig = parseAuthConfig(import.meta.env);

createRoot(rootElement).render(
  <StrictMode>
    {authConfig.ok ? (
      <App authClient={createMsalAuthClient(authConfig.config)} />
    ) : (
      <ConfigurationProblem />
    )}
  </StrictMode>,
);
