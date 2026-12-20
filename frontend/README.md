# Frontend

React, TypeScript and Vite. Node 26 (pinned in `.nvmrc`).

```bash
npm ci               # install from the lockfile
npm run dev          # dev server. It sends /api to http://localhost:8000
npm run format && npm run lint && npm run typecheck && npm test
npm run build        # production build in dist/
```

The production image is made by the `Dockerfile`. It serves the build with nginx on port 8080. The health check is `GET /healthz`.

`tsconfig.json`, `eslint.config.js` and `.prettierrc.json` follow [standards/tooling.md](../standards/tooling.md). Each deviation has a comment in the file.
