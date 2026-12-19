# JavaScript & TypeScript Standards

**Baseline: ES2022+, TypeScript 5+** · Formatter: Prettier · Linter: ESLint (flat config)

Rules `JS-01` → `JS-18`. Cross-language rules live in [README.md](README.md);
config files to copy are in [tooling.md](tooling.md).

---

### JS-01 — TypeScript for new code; typed JSDoc for the rest

New packages and new files are TypeScript with `strict: true`. Existing
JavaScript files that cannot be converted yet carry JSDoc types and are checked
with `// @ts-check` — an untyped module is a module nobody can refactor safely.

### JS-02 — ES modules and named exports

`import` / `export` only; no `require` in source (build tooling excepted).
Export named bindings so that renames are mechanical and auto-import works.
Default exports hide the symbol's name from every importer and make
re-exporting ambiguous.

```js
// Avoid
export default function parse(input) { ... }

// Prefer
export function parseInvoice(input) { ... }
```

Single-component framework files (a React route, a Vue SFC) are the one
exception where a default export is expected by the tooling.

### JS-03 — `const` by default, `let` when reassigned, never `var`

`var` is function-scoped and hoisted, which makes its lifetime unreadable. If a
`let` is reassigned more than once, consider whether the logic wants a function
that returns a value instead.

### JS-04 — Strict equality, with one exception

Always `===` and `!==`. The single allowed loose comparison is `== null`, which
tests for `null` and `undefined` together and is clearer than two checks.

### JS-05 — `??` for defaults, not `||`

`||` falls through on every falsy value, so `0`, `""`, and `false` get silently
replaced. Use `??` whenever the fallback should only apply to `null` /
`undefined`, and `?.` instead of chained `&&` guards.

```js
// Avoid
const pageSize = opts.pageSize || 20;      // 0 becomes 20
const city = user && user.address && user.address.city;

// Prefer
const pageSize = opts.pageSize ?? 20;
const city = user?.address?.city;
```

### JS-06 — `async` / `await`, not `.then` chains

Pick one style per function and stay in it. Mixing `await` with `.then` in the
same body makes the ordering genuinely hard to reason about, and the error
handling lands in two different places.

### JS-07 — No floating promises

Every promise is awaited, returned, or explicitly handled. An unawaited promise
loses its rejection and finishes in an order nobody controls. Independent work
runs concurrently on purpose.

```js
// Avoid
items.forEach(async (item) => { await save(item); });  // returns before saving
sendEmail(user);                                        // rejection vanishes

// Prefer
await Promise.all(items.map((item) => save(item)));
void sendEmail(user).catch((err) => logger.error({ err }, "email failed"));
```

Use `Promise.allSettled` when one failure must not cancel the rest, and
`for await (const x of ...)` when the work must be sequential.

### JS-08 — Throw `Error` objects, and keep the cause

Throwing a string or an object literal loses the stack trace. Subclass `Error`
for domain failures and pass `{ cause }` when re-throwing so the original is
still reachable.

```js
// Avoid
throw `invoice ${id} not found`;

// Prefer
class InvoiceNotFound extends Error {
  constructor(id, options) {
    super(`invoice ${id} not found`, options);
    this.name = "InvoiceNotFound";
    this.invoiceId = id;
  }
}
throw new InvoiceNotFound(id, { cause: dbError });
```

### JS-09 — A caught error is `unknown` until you narrow it

With `useUnknownInCatchVariables` on, `catch (err)` gives you `unknown`. Narrow
before you touch it — `err.message` on a thrown string is itself a crash inside
your error handler.

```ts
try {
  await publish(doc);
} catch (err: unknown) {
  if (err instanceof ValidationError) return err.issues;
  logger.error({ err }, "publish failed");
  throw err;
}
```

### JS-10 — Don't mutate arguments or shared state

Functions return new values rather than editing what they were handed. Mutating
a parameter makes the caller's data change under them, which is the hardest
class of bug to trace in an async codebase.

```js
// Avoid
function applyDefaults(config) { config.retries ??= 3; return config; }

// Prefer
function applyDefaults(config) { return { retries: 3, ...config }; }
```

For deep copies use `structuredClone(value)` — never
`JSON.parse(JSON.stringify(value))`, which destroys `Date`, `Map`, `Set`,
`undefined`, and cyclic references.

### JS-11 — No `any`, no non-null assertion without a reason

`any` turns off checking for everything downstream of it. Use `unknown` and
narrow, a generic, or a discriminated union. `!` and `as` are assertions that
the compiler cannot verify, so each one carries a comment saying why it holds.

```ts
// Avoid
const user = res.data as User;
element!.focus();

// Prefer
const user = UserSchema.parse(res.data);        // validated at the boundary
// Non-null: ref is set in the parent's render before this effect runs.
inputRef.current!.focus();
```

### JS-12 — Model state as unions, not optional flags

Three booleans describe eight states, most of which are impossible. A
discriminated union lets the compiler reject them.

```ts
// Avoid
type Req = { loading: boolean; data?: Invoice; error?: Error };

// Prefer
type Req =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "ok"; data: Invoice }
  | { status: "failed"; error: Error };
```

### JS-13 — Array methods for transforms, loops for effects

`map` / `filter` / `reduce` when you are producing a value; a `for...of` loop
when you are performing an effect, especially an awaited one. Never use `map`
for side effects, and keep `reduce` to accumulations a reader can hold in their
head — if it builds an object across twenty lines, write the loop.

### JS-14 — Every subscription has a teardown

Event listeners, intervals, observers, sockets, and in-flight fetches are torn
down by whoever created them. Pass an `AbortSignal` wherever one is accepted and
return the cleanup from effects.

```js
const controller = new AbortController();
window.addEventListener("resize", onResize, { signal: controller.signal });
const res = await fetch(url, { signal: controller.signal });
// one call removes the listener and cancels the request
controller.abort();
```

### JS-15 — No `console` in shipped code

`console.log` is for your local loop and does not survive review. Application
code uses the project logger so output is structured, levelled, and routable.
The lint rule permits `console.warn` and `console.error` only in top-level
error handlers.

### JS-16 — Dates are UTC instants; format at the edge

Store and transmit ISO-8601 UTC strings (`2026-12-19T14:03:00Z`). Never build a
date by string slicing, never assume the runtime's timezone, and never compare
formatted strings. Format for humans only at the point of display, with `Intl`:

```js
new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeZone: tz })
  .format(new Date(invoice.issuedAt));
```

Use the platform `Intl` APIs or a small library (`date-fns`, Temporal when
available). Do not add Moment.js to anything.

### JS-17 — Validate external data at the boundary

Anything arriving from the network, `localStorage`, a query string, or a file is
`unknown` no matter what the type annotation claims. Parse it with a schema
(Zod, Valibot) at the entry point, and let the rest of the code work with a
real type. A type assertion on a fetch response is a lie the compiler believes.

### JS-18 — Package hygiene

`package.json` declares `"type": "module"` and an `"engines"` field pinning the
Node major. Dependencies that only run in the build or test go in
`devDependencies`. Libraries declare their public entry points in `"exports"`
and nothing else is importable. Applications commit the lockfile and install
with `npm ci` in CI — never `npm install`.
