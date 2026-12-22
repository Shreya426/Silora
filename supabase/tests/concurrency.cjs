// Optional native test. Resolve test-only dependencies from a separate tools directory.
const fs = require("fs"),
  path = require("path"),
  crypto = require("crypto"),
  cp = require("child_process"),
  assert = require("assert/strict");
const root = path.resolve(__dirname, "../..");
const tools = path.resolve(process.argv[2]);
const { Client } = require(path.join(tools, "node_modules/pg"));
const bin = path.join(
  tools,
  "node_modules/@embedded-postgres/windows-x64/native/bin",
);
const read = (p) => fs.readFileSync(path.join(root, p), "utf8");
const data = fs.mkdtempSync(
    path.join(require("node:os").tmpdir(), "silora-test-db-"),
  ),
  pw = crypto.randomBytes(24).toString("hex"),
  port = crypto.randomInt(49152, 64000);
const run = (cmd, args) => {
  let r = cp.spawnSync(path.join(bin, cmd + ".exe"), args, {
    windowsHide: true,
    stdio: cmd === "pg_ctl" ? "ignore" : "pipe",
    encoding: "utf8",
    timeout: 60000,
  });
  if (r.status !== 0)
    throw Error((r.stderr || r.error?.message || r.stdout || "").slice(-500));
};
const conn = {
  host: "127.0.0.1",
  port,
  user: "postgres",
  database: "postgres",
  password: pw,
  statement_timeout: 12000,
};
let started = false;
const a = new Client(conn),
  b = new Client(conn);
(async () => {
  try {
    fs.writeFileSync(data + ".pw", pw);
    try {
      run("initdb", [
        "-D",
        data,
        "-U",
        "postgres",
        "--pwfile=" + data + ".pw",
        "-A",
        "scram-sha-256",
        "--locale=C",
        "-E",
        "UTF8",
      ]);
    } finally {
      fs.unlinkSync(data + ".pw");
    }
    run("pg_ctl", [
      "-D",
      data,
      "-l",
      data + ".log",
      "-o",
      "-h 127.0.0.1 -p " + port,
      "-w",
      "start",
    ]);
    started = true;
    await a.connect();
    await b.connect();
    console.log((await a.query("show server_version")).rows);
    const mock = read("supabase/tests/local-bootstrap.sql");
    await a.query(mock);
    const files = fs
      .readdirSync(root + "/supabase/migrations")
      .filter(
        (x) =>
          x.endsWith(".sql") && x <= "20261220000100_document_intelligence.sql",
      )
      .sort();
    const suite = read(
      "supabase/tests/database/document_intelligence.test.sql",
    ).replace(/^(create extension|select plan|select \* from finish).*$/gm, "");
    for (const file of files.slice(0, -1))
      await a.query(read("supabase/migrations/" + file));
    await a.query(suite.split("select is(")[0] + "commit;");
    await a.query(
      "insert into public.extracted_facts(workspace_id,case_id,document_id,fact_type,raw_value,source_locator,extraction_method,extractor_version,confidence) select workspace_id,case_id,id,'legacy','1','{\"page\":1}','fixture','1',1 from public.documents",
    );
    await a.query(read("supabase/migrations/" + files.at(-1)));
    console.log("PASS populated migration with legacy fact");
    const u = (i) => "10000000-0000-4000-8000-00000000000" + i;
    const asOwner = async (c) =>
      c.query(
        "set role authenticated;set request.jwt.claim.sub='" + u(1) + "'",
      );
    await asOwner(a);
    await asOwner(b);
    const enqueue = "select public.enqueue_document($1,$1,$2,'v1') id";
    const ids = await Promise.all([
      a.query(enqueue, [u(1), u(2)]),
      b.query(enqueue, [u(1), u(2)]),
    ]);
    assert.equal(ids[0].rows[0].id, ids[1].rows[0].id);
    console.log("PASS concurrent enqueue deduplication");
    await a.query("reset role;begin");
    await b.query("reset role");
    const claim = "select id from silora_private.claim_document_job($1,120)";
    const j = (await a.query(claim, [u(5)])).rows[0].id;
    assert.equal((await b.query(claim, [u(4)])).rowCount, 0);
    await a.query("commit");
    console.log("PASS SKIP LOCKED");
    const ex = (
      await a.query(
        "select silora_private.publish_document_extraction($1,$2,1,'completed',1,$3,$4,'{}','[]') id",
        [
          j,
          u(5),
          JSON.stringify({
            decision: "known",
            category: "invoice",
            confidence: 1,
          }),
          JSON.stringify([
            {
              fact_type: "invoice.seller",
              raw_value: "Sample",
              source_locator: { kind: "page", page: 1 },
              confidence: 1,
              extraction_method: "text",
            },
            {
              fact_type: "invoice.buyer",
              raw_value: "SAMPLE",
              source_locator: { kind: "page", page: 1 },
              confidence: 1,
              extraction_method: "text",
            },
            {
              fact_type: "invoice.total",
              raw_value: "1",
              source_locator: { kind: "page", page: 1 },
              confidence: 1,
              extraction_method: "text",
            },
          ]),
        ],
      )
    ).rows[0].id;
    await asOwner(a);
    await asOwner(b);
    await b.query("set request.jwt.claim.sub='" + u(3) + "'");
    await a.query("begin");
    const review =
      "select public.review_document_extraction($1,$1,$2,0,'confirmed')";
    await a.query(review, [u(1), ex]);
    const pending = b.query(review, [u(1), ex]).then(
      () => null,
      (e) => e.code,
    );
    // Prove session B is blocked on A before committing.
    let blocked = false;
    for (let retry = 0; retry < 100 && !blocked; retry++) {
      blocked = (
        await a.query(
          "select pg_backend_pid()=any(pg_blocking_pids($1)) as waiting",
          [b.processID],
        )
      ).rows[0].waiting;
      if (!blocked) await new Promise((resolve) => setTimeout(resolve, 25));
    }
    assert.ok(blocked);
    await a.query("commit");
    assert.equal(await pending, "PT409");
    console.log("PASS competing reviewers exactly one decision");
    assert.equal(
      (await b.query("select * from public.document_extraction_reviews"))
        .rowCount,
      1,
    );
    if (
      process.argv.includes("--pipeline") ||
      process.argv.includes("--governance")
    ) {
      await a.query("reset role");
      await a.query(
        read("supabase/migrations/20261220000200_document_worker.sql"),
      );
      await a.query(
        read("supabase/migrations/20261220000300_review_integrity.sql"),
      );
      await a.query(read("supabase/migrations/20261221000100_governance.sql"));
      await a.query(
        read("supabase/migrations/20261222000100_governance_revisions.sql"),
      );
      await a.query(
        read("supabase/migrations/20261223000100_reconciliation.sql"),
      );
      await a.query(
        read("supabase/migrations/20261224000100_intelligence.sql"),
      );
      await a.query(
        read("supabase/migrations/20261225000100_investigations.sql"),
      );
      await a.query(read("supabase/migrations/20261226000100_operations.sql"));
      await a.query(
        "insert into silora_private.governance_reports(workspace_id,document_id,extraction_id,report) select workspace_id,document_id,id,'{}' from public.document_extractions where id=$1",
        [ex],
      );
      const observed = (
        await a.query(
          "insert into silora_private.entity_observations(workspace_id,document_id,extraction_id,fact_id,kind,display,alias) select workspace_id,document_id,extraction_id,id,'party',raw_value#>>'{}','sample' from public.extracted_facts where extraction_id=$1 and fact_type in ('invoice.seller','invoice.buyer') returning id",
          [ex],
        )
      ).rows;
      assert.equal(observed.length, 2);
      await asOwner(a);
      await a.query("begin");
      const decide =
        "select public.resolve_entity_pair($1,$1,$2,$3,$4,0,$5) as revision";
      const pair = [u(1), ex, observed[0].id, observed[1].id];
      assert.equal(
        (await a.query(decide, [...pair, "same"])).rows[0].revision,
        1,
      );
      const rival = b.query(decide, [...pair, "distinct"]).then(
        () => null,
        (e) => e.code,
      );
      let waiting = false;
      for (let retry = 0; retry < 100 && !waiting; retry++) {
        waiting = (
          await a.query(
            "select pg_backend_pid()=any(pg_blocking_pids($1)) as waiting",
            [b.processID],
          )
        ).rows[0].waiting;
        if (!waiting) await new Promise((resolve) => setTimeout(resolve, 25));
      }
      await a.query("commit");
      assert.ok(waiting);
      assert.equal(await rival, "PT409");
      await a.query("reset role");
      assert.equal(
        (await a.query("select * from silora_private.entity_decisions"))
          .rowCount,
        1,
      );
      console.log("PASS competing entity reviewers exactly one resolution");
      await asOwner(a);
      await a.query(
        "select public.review_document_extraction($1,$1,$2,1,'corrected',(select id from public.extracted_facts where extraction_id=$2 and fact_type='invoice.total'),'\"2.00\"')",
        [u(1), ex],
      );
      await a.query("reset role");
      await b.query("reset role");
      await a.query("begin");
      const claim = "select silora_private.take_projection() as projection";
      const first = (await a.query(claim)).rows[0].projection;
      assert.equal(first.revision, 2);
      assert.equal((await b.query(claim)).rows[0].projection, null);
      await a.query("commit");
      assert.equal((await b.query(claim)).rows[0].projection, null);
      await a.query(
        'select silora_private.finish_projection($1,\'{"status":"failed"}\')',
        [first.token],
      );
      console.log("PASS concurrent projection ownership");
      if (process.argv.includes("--governance")) {
        await asOwner(a);
        const current = (
          await a.query("select public.reconciliation_state($1,$1) as state", [
            u(1),
          ])
        ).rows[0].state;
        await a.query("reset role");
        const save = "select public.append_reconciliation($1,$1,$2,$3,$4)";
        const payload = (actor) => [
          u(1),
          actor,
          JSON.stringify({
            request_id: require("node:crypto").randomUUID(),
            version: 0,
            digest: current.digest,
            action: "start",
          }),
          JSON.stringify({ decisions: {} }),
        ];
        await a.query("begin");
        await a.query(save, payload(u(1)));
        const blockedReview = b.query(save, payload(u(3))).then(
          () => null,
          (e) => e.code,
        );
        let competing = false;
        for (let i = 0; i < 100 && !competing; i++) {
          competing = (
            await a.query(
              "select pg_backend_pid()=any(pg_blocking_pids($1)) as waiting",
              [b.processID],
            )
          ).rows[0].waiting;
          if (!competing)
            await new Promise((resolve) => setTimeout(resolve, 25));
        }
        await a.query("commit");
        assert.ok(competing);
        assert.equal(await blockedReview, "PT409");
        console.log("PASS competing reconciliation reviewers");
        const run = (
          await a.query(
            "select public.save_intelligence($1,$1,$1,1,$2,$3) id",
            [
              u(1),
              current.digest,
              JSON.stringify({
                window: {},
                findings: [{ category: "network", id: "example" }],
              }),
            ],
          )
        ).rows[0].id;
        await asOwner(a);
        await asOwner(b);
        await b.query("set request.jwt.claim.sub='" + u(3) + "'");
        const reviewPattern = "select public.intelligence_state($1,$1,$2,$3)";
        const args = [
          u(1),
          run,
          JSON.stringify({
            finding: "example",
            expected: 0,
            action: "deferred",
            note: "",
          }),
        ];
        await a.query("begin");
        await a.query(reviewPattern, args);
        const competingPattern = b.query(reviewPattern, args).then(
          () => null,
          (e) => e.code,
        );
        let waited = false;
        for (let i = 0; i < 100 && !waited; i++) {
          waited = (
            await a.query(
              "select pg_backend_pid()=any(pg_blocking_pids($1)) as waiting",
              [b.processID],
            )
          ).rows[0].waiting;
          if (!waited) await new Promise((resolve) => setTimeout(resolve, 25));
        }
        await a.query("commit");
        assert.ok(waited);
        assert.equal(await competingPattern, "PT409");
        console.log("PASS concurrent finding review");
        await a.query("reset role");
        await b.query("reset role");
        const appendTurn =
          "select public.append_investigation($1,$1,$1,1,$2,1,$3,$4)";
        const turnArgs = [
          u(1),
          current.digest,
          JSON.stringify({
            session: u(4),
            run,
            expected: 0,
            objective: "Synthetic",
          }),
          JSON.stringify({ status: "answered" }),
        ];
        const outcomes = await Promise.allSettled([
          a.query(appendTurn, turnArgs),
          b.query(appendTurn, turnArgs),
        ]);
        assert.equal(
          outcomes.filter((o) => o.status === "fulfilled").length,
          1,
        );
        assert.equal(
          outcomes.find((o) => o.status === "rejected").reason.code,
          "PT409",
        );
        await Promise.all(
          [a, b].map((client, index) =>
            client.query(appendTurn, [
              u(1),
              current.digest,
              JSON.stringify({
                session: u(index + 6),
                run,
                expected: 0,
                objective: "Separate",
              }),
              turnArgs[3],
            ]),
          ),
        );
        console.log(
          "PASS concurrent investigation sessions and competing turns",
        );
        const fingerprint = `select
            (select jsonb_agg(to_jsonb(r) order by r.version) from silora_private.case_reconciliations r) ledger,
            (select jsonb_agg(to_jsonb(t) order by t.session_id,t.sequence) from silora_private.investigation_turns t) turns,
            (select jsonb_agg(to_jsonb(f) order by f.run_id,f.finding,f.expected) from silora_private.finding_reviews f) decisions,
            (select jsonb_agg(d.sha256 order by d.id) from public.documents d) originals`;
        const before = (await a.query(fingerprint)).rows;
        assert.ok(
          before[0].turns.length >= 3 &&
            before[0].ledger.length &&
            before[0].decisions.length,
        );
        await a.end();
        await b.end();
        const maintenance = new Client({ ...conn, database: "template1" });
        await maintenance.connect();
        try {
          await maintenance.query(
            "create database recovery_snapshot template postgres",
          );
          await maintenance.query(
            "create database restored_verification template recovery_snapshot",
          );
        } finally {
          await maintenance.end();
        }
        const restored = new Client({
          ...conn,
          database: "restored_verification",
        });
        await restored.connect();
        try {
          assert.deepEqual((await restored.query(fingerprint)).rows, before);
          const plan = await restored.query(
            "explain (analyze,format json) select public.dashboard_overview($1)",
            [u(1)],
          );
          console.log(
            "PASS local snapshot restore and exact ledger comparison, dashboard SQL ms",
            plan.rows[0]["QUERY PLAN"][0]["Execution Time"],
          );
        } finally {
          await restored.end();
        }
      }
    }
    if (process.argv.includes("--pipeline")) {
      const check = cp.spawnSync(
        path.join(root, "services/api/.venv/Scripts/python.exe"),
        ["services/api/tests/local_pipeline.py"],
        {
          cwd: root,
          windowsHide: true,
          encoding: "utf8",
          timeout: 640000,
          input: JSON.stringify(conn),
        },
      );
      console.log(check.stdout);
      if (check.status !== 0)
        throw Error(check.stderr?.slice(-1000) || "Pipeline check failed");
    }
  } finally {
    await Promise.allSettled([a.end(), b.end()]);
    if (started) run("pg_ctl", ["-D", data, "-m", "fast", "-w", "stop"]);
    // Only this invocation's mkdtemp directory is eligible for removal after shutdown.
    const temp = fs.realpathSync(require("node:os").tmpdir());
    if (
      path.dirname(fs.realpathSync(data)) === temp &&
      /^silora-test-db-[a-zA-Z0-9]{6}$/.test(path.basename(data)) &&
      !fs.existsSync(path.join(data, "postmaster.pid"))
    ) {
      fs.rmSync(data, { recursive: true });
      if (fs.existsSync(data + ".log")) fs.unlinkSync(data + ".log");
    }
  }
})().catch((e) => {
  console.log(e.message, e.code, e.where, e.position);
  process.exitCode = 1;
});
