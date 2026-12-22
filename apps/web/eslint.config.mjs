import next from "eslint-config-next/core-web-vitals";
import ts from "eslint-config-next/typescript";
const config = [
  ...next,
  ...ts,
  { ignores: ["playwright-report/**", "test-results/**", ".next-e2e/**"] },
];
export default config;
