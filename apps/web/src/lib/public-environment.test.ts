import { execFileSync } from "node:child_process";
import {
  copyFileSync,
  mkdirSync,
  mkdtempSync,
  writeFileSync,
  rmSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, it } from "vitest";

it("only forwards approved public settings from the shared root", () => {
  const sandbox = mkdtempSync(join(tmpdir(), "silora-settings-"));
  try {
    const scripts = join(sandbox, "apps", "web", "scripts");
    mkdirSync(scripts, { recursive: true });
    const loader = join(scripts, "load-public-environment.mjs");
    copyFileSync("scripts/load-public-environment.mjs", loader);
    writeFileSync(
      join(sandbox, ".env"),
      [
        "NEXT_PUBLIC_API_URL=https://api.example",
        "NEXT_PUBLIC_SUPABASE_URL=https://project.example",
        "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=sb_publishable_fixture",
        "NEXT_PUBLIC_OTHER=ignored",
        "SUPABASE_SECRET_KEY=unused",
        "GROQ_API_KEY=unused",
      ].join("\n"),
    );
    const output = execFileSync(
      process.execPath,
      [
        "--import",
        "./load-public-environment.mjs",
        "-p",
        "JSON.stringify(process.env)",
      ],
      {
        cwd: scripts,
        env: {
          NODE_ENV: "test",
          NEXT_PUBLIC_API_URL: "https://override.example",
        },
        encoding: "utf8",
      },
    );
    const settings = JSON.parse(output);
    expect(settings.NEXT_PUBLIC_API_URL).toBe("https://override.example");
    expect(settings.NEXT_PUBLIC_SUPABASE_URL).toBe("https://project.example");
    expect(settings.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY).toBe(
      "sb_publishable_fixture",
    );
    for (const name of [
      "GROQ_API_KEY",
      "SUPABASE_SECRET_KEY",
      "NEXT_PUBLIC_OTHER",
    ])
      expect(settings[name]).toBeUndefined();
  } finally {
    rmSync(sandbox, { recursive: true, force: true });
  }
});
