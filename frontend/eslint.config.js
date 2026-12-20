import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import ts from "typescript-eslint";

// Deviation from standards/tooling.md: ts.config() deprecated hai, defineConfig() use kiya.
export default defineConfig(
  { ignores: ["dist", "coverage"] },
  js.configs.recommended,
  ...ts.configs.strictTypeChecked,
  {
    languageOptions: {
      parserOptions: {
        projectService: { allowDefaultProject: ["eslint.config.js"] },
      },
    },
    rules: {
      eqeqeq: ["error", "always", { null: "ignore" }], // JS-04
      "no-var": "error", // JS-03
      "prefer-const": "error", // JS-03
      "no-console": ["error", { allow: ["warn", "error"] }], // JS-15
      "no-param-reassign": ["error", { props: true }], // JS-10
      "@typescript-eslint/no-explicit-any": "error", // JS-11
      "@typescript-eslint/no-floating-promises": "error", // JS-07
      "@typescript-eslint/no-misused-promises": "error", // JS-07
      "@typescript-eslint/await-thenable": "error",
      "@typescript-eslint/no-non-null-assertion": "warn", // JS-11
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
    // JS-02 exception: Vite aur ESLint config file mein default export maangte hain.
    files: ["*.config.js", "*.config.ts"],
    rules: { "no-restricted-syntax": "off" },
  },
  {
    files: ["**/*.test.ts", "**/*.test.tsx", "**/*.spec.ts"],
    rules: { "@typescript-eslint/no-non-null-assertion": "off" },
  },
);
