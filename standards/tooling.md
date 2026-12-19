# Tooling Baseline

Copy these into a new repo. The point of checking configuration in is that the
standards in [python.md](python.md) and [javascript.md](javascript.md) are
mostly enforced by machines — anything a tool can catch should never reach a
human reviewer.

---

## Python

### `pyproject.toml`

```toml
[project]
requires-python = ">=3.11"

[tool.ruff]
line-length = 88
target-version = "py311"

[tool.ruff.lint]
select = [
  "E", "F", "W",    # pycodestyle + pyflakes
  "I",              # import sorting
  "N",              # pep8-naming
  "UP",             # pyupgrade — modern syntax (PY-03)
  "B",              # bugbear — includes mutable defaults (PY-05)
  "A",              # builtin shadowing
  "C4",             # comprehension clarity (PY-12)
  "DTZ",            # naive datetime
  "LOG", "G",       # logging correctness (PY-07)
  "PTH",            # pathlib over os.path (PY-11)
  "RET", "SIM",     # returns and simplifications
  "TRY",            # exception antipatterns (PY-08)
  "RUF",
]
ignore = ["TRY003"]  # long messages inside raise are fine for us

[tool.ruff.lint.per-file-ignores]
"tests/*" = ["S101"]  # assert is the point

[tool.mypy]
python_version = "3.11"
strict = true
warn_unreachable = true
enable_error_code = ["ignore-without-code", "redundant-expr", "truthy-bool"]

[[tool.mypy.overrides]]
module = ["untyped_vendor.*"]
ignore_missing_imports = true

[tool.pytest.ini_options]
addopts = "-q --strict-markers --strict-config"
testpaths = ["tests"]
filterwarnings = ["error"]
```

`enable_error_code = ["ignore-without-code"]` is what makes bare
`# type: ignore` fail CI (PY-14). `filterwarnings = ["error"]` turns
deprecation warnings into test failures while they are still cheap to fix.

### `.pre-commit-config.yaml`

```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.8.4
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: check-merge-conflict
      - id: end-of-file-fixer
      - id: trailing-whitespace
      - id: check-added-large-files
      - id: detect-private-key
```

Environments are managed with `uv` (or `venv` + pinned `requirements.txt`).
Never install into the system interpreter.

---

## JavaScript / TypeScript

### `tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true,
    "noImplicitOverride": true,
    "noFallthroughCasesInSwitch": true,
    "useUnknownInCatchVariables": true,
    "verbatimModuleSyntax": true,
    "isolatedModules": true,
    "skipLibCheck": true
  }
}
```

`noUncheckedIndexedAccess` is the highest-value flag on that list: it makes
`arr[0]` possibly-undefined, which is the truth. `exactOptionalPropertyTypes`
stops `{ name?: string }` from silently accepting an explicit `undefined`.

### `eslint.config.js`

```js
import js from "@eslint/js";
import ts from "typescript-eslint";

export default ts.config(
  js.configs.recommended,
  ...ts.configs.strictTypeChecked,
  {
    languageOptions: {
      parserOptions: { projectService: true },
    },
    rules: {
      "eqeqeq": ["error", "always", { null: "ignore" }],         // JS-04
      "no-var": "error",                                        // JS-03
      "prefer-const": "error",                                  // JS-03
      "no-console": ["error", { allow: ["warn", "error"] }],    // JS-15
      "no-param-reassign": ["error", { props: true }],          // JS-10
      "@typescript-eslint/no-explicit-any": "error",            // JS-11
      "@typescript-eslint/no-floating-promises": "error",       // JS-07
      "@typescript-eslint/no-misused-promises": "error",        // JS-07
      "@typescript-eslint/await-thenable": "error",
      "@typescript-eslint/no-non-null-assertion": "warn",       // JS-11
      "@typescript-eslint/consistent-type-imports": "error",
      "@typescript-eslint/switch-exhaustiveness-check": "error", // JS-12
      "no-restricted-syntax": [
        "error",
        {
          selector: "ExportDefaultDeclaration",
          message: "Use a named export (JS-02).",
        },
      ],
    },
  },
  {
    files: ["**/*.test.ts", "**/*.spec.ts"],
    rules: { "@typescript-eslint/no-non-null-assertion": "off" },
  },
);
```

`strictTypeChecked` requires type information, so `projectService: true` is not
optional — without it the promise rules silently do nothing.

### `package.json`

```json
{
  "type": "module",
  "engines": { "node": ">=22" },
  "scripts": {
    "lint": "eslint .",
    "format": "prettier --check .",
    "typecheck": "tsc --noEmit",
    "test": "vitest run"
  }
}
```

### `.prettierrc.json`

```json
{ "semi": true, "singleQuote": false, "trailingComma": "all", "printWidth": 90 }
```

Prettier settings are deliberately boring and not up for discussion (JS-00, so
to speak — see the formatter note in [README.md](README.md)).

---

## CI gates

A pull request cannot merge until all of these pass. They run in parallel, and
each one maps to rules above rather than to taste.

| Gate | Python | JavaScript |
|---|---|---|
| Format | `ruff format --check .` | `prettier --check .` |
| Lint | `ruff check .` | `eslint .` |
| Types | `mypy .` | `tsc --noEmit` |
| Tests | `pytest` | `vitest run` |
| Deps | `uv lock --check` + `pip-audit` | `npm ci` + `npm audit --audit-level=high` |

Two conventions keep the gates honest:

- **No `continue-on-error`.** A gate that is allowed to fail is not a gate.
- **Warnings are errors in CI, not locally.** Local runs stay fast and
  forgiving; the merge queue does not.
