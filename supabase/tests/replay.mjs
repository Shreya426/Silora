// PostgreSQL smoke harness. Only the Supabase schemas and TAP assertions are simulated.
import { PGlite } from "@electric-sql/pglite";
import { pgcrypto } from "@electric-sql/pglite/contrib/pgcrypto";
import { readFileSync, readdirSync } from "node:fs";
const db = new PGlite({ extensions: { pgcrypto } });
try {
  await db.exec(readFileSync("supabase/tests/local-bootstrap.sql", "utf8"));
  for (const file of readdirSync("supabase/migrations")
    .filter((x) => x.endsWith(".sql"))
    .sort()) {
    await db.exec(readFileSync("supabase/migrations/" + file, "utf8"));
    console.log(file);
  }
  for (const file of readdirSync("supabase/tests/database")
    .filter((x) => x.endsWith(".test.sql"))
    .sort()) {
    console.log(file);
    const source = readFileSync("supabase/tests/database/" + file, "utf8");
    const tests = source.replace(
      /^(create extension|select plan|select \* from finish).*$/gm,
      "",
    );
    const results = await db.exec(tests);
    const assertions = results
      .flatMap((x) => x.rows)
      .filter((row) => "is" in row || "throws_ok" in row);
    if (assertions.length !== Number(source.match(/select plan\((\d+)\)/)?.[1]))
      throw Error("TAP plan mismatch");
    console.log(assertions.length, "passed");
  }
} catch (e) {
  console.error(e.message, e.detail, e.position, e.where, e.code);
  process.exitCode = 1;
} finally {
  await db.close();
}
