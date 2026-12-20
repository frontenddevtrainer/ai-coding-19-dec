# Frontend

React, TypeScript and Vite. Node 26 (pinned in `.nvmrc`).

```bash
npm ci               # install from the lockfile
npm run dev          # dev server. It sends /api to http://localhost:8000
npm run format && npm run lint && npm run typecheck && npm test
npm run build        # production build in dist/
```

The production image is made by the `Dockerfile`. It serves the build with nginx on port 8080. The health check is `GET /healthz`.

## Sign-in

The app signs in with Microsoft Entra ID. It uses the authorization code flow with PKCE through `@azure/msal-browser`. Only `src/auth/msalAuthClient.ts` imports MSAL. The rest of the app uses the `AuthClient` interface.

- MSAL keeps the session in `sessionStorage`. The session ends when the tab closes.
- Sign-out clears the MSAL cache and ends the session at Entra ID. The view goes to the signed-out state first.
- After sign-in, the app calls `GET /api/me` with the access token as a Bearer header. It shows the name from the response.

The tenant ID and the client ID are public values. They are not secrets. The app reads them from Vite build variables. The values are in the JavaScript bundle. Set them when you build:

| Variable               | Function                                                             |
| ---------------------- | -------------------------------------------------------------------- |
| `VITE_ENTRA_TENANT_ID` | GUID of the Entra ID tenant.                                         |
| `VITE_ENTRA_CLIENT_ID` | GUID of the SPA app registration.                                    |
| `VITE_ENTRA_API_SCOPE` | Scope of the API. Example: `api://<api-client-guid>/access_as_user`. |

For local work, put the variables in `.env.local`. Git ignores this file. For the Docker image, pass them as `--build-arg`. If a variable is missing or wrong, the build still works. The app then shows a set-up message and no sign-in button.

`tsconfig.json`, `eslint.config.js` and `.prettierrc.json` follow [standards/tooling.md](../standards/tooling.md). Each deviation has a comment in the file.
