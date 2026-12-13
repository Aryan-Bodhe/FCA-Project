// Deliberately small. The type checker already catches most of what a linter
// would, and `tsc --noEmit` runs as part of the build. What it cannot catch is
// a React hook with an incomplete dependency list -- a keyboard handler that
// closed over a stale value and silently stopped working is exactly the bug
// this config exists to prevent -- so the hooks rules are the point of it.
import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist/**", "src/api/schema.d.ts"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["**/*.{ts,tsx}"],
    plugins: { "react-hooks": reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-hooks/exhaustive-deps": "error",
      // Leading underscore is the usual way to say "deliberately unused".
      "@typescript-eslint/no-unused-vars": [
        "error",
        { argsIgnorePattern: "^_", varsIgnorePattern: "^_" },
      ],
    },
  },
);
