import { test } from "@playwright/test";
import { createServer, request as forward } from "node:http";
import { readFileSync } from "node:fs";

import { randomUUID } from "node:crypto";

export const user = {
  id: randomUUID(),
  email: "fixture@example.invalid",
  role: "authenticated",
  aud: "authenticated",
  app_metadata: {},
  user_metadata: {},
  created_at: new Date().toISOString(),
};
export const access = randomUUID();
const secondAccess = randomUUID();
const secondUser = {
  ...user,
  id: randomUUID(),
  email: "second@example.invalid",
};
const secondWorkspace = {
  id: randomUUID(),
  role: "owner",
  name: "Second business",
  has_cases: true,
};
export const workspace = {
  id: randomUUID(),
  role: "owner",
  name: "Fictional business",
};
export const state = {
  hasWorkspace: true,
  hasCases: false,
  rejectCode: false,
  providerEnabled: true,
  failListing: false,
  internalFailure: false,
};

const fixture = createServer((req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "http://127.0.0.1:3301");
  res.setHeader(
    "Access-Control-Allow-Headers",
    "authorization,content-type,apikey,x-client-info,x-supabase-api-version",
  );
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS");
  if (req.method === "OPTIONS") {
    res.statusCode = 204;
    return res.end();
  }
  res.setHeader("content-type", "application/json");
  const path = req.url?.split("?")[0];
  if (path === "/auth/v1/settings")
    return res.end(
      JSON.stringify({ external: { google: state.providerEnabled } }),
    );
  if (path === "/auth/v1/authorize") {
    const target = new URL(req.url!, "http://127.0.0.1:55439").searchParams;
    if (
      target.get("provider") !== "google" ||
      !target.get("code_challenge") ||
      target.get("redirect_to") !== "http://127.0.0.1:3301/auth/callback"
    ) {
      res.statusCode = 400;
      return res.end("{}");
    }
    res.writeHead(302, {
      Location:
        "http://127.0.0.1:3301/auth/callback?code=synthetic&next=https://untrusted.invalid",
    });
    return res.end();
  }
  if (path === "/auth/v1/token" && state.rejectCode) {
    res.statusCode = 400;
    return res.end(JSON.stringify({ error: "invalid_grant" }));
  }
  if (path === "/auth/v1/signup") return res.end(JSON.stringify(user));
  if (path === "/auth/v1/token" && req.url?.includes("grant_type=password")) {
    let raw = "";
    req.on("data", (chunk) => (raw += chunk));
    req.on("end", () => {
      const second = JSON.parse(raw).email === secondUser.email;
      res.end(
        JSON.stringify({
          access_token: second ? secondAccess : access,
          refresh_token: randomUUID(),
          expires_in: 3600,
          token_type: "bearer",
          user: second ? secondUser : user,
        }),
      );
    });
    return;
  }
  if (path === "/auth/v1/token")
    return res.end(
      JSON.stringify({
        access_token: access,
        refresh_token: randomUUID(),
        expires_in: 3600,
        token_type: "bearer",
        user,
      }),
    );
  if (
    req.headers.authorization === "Bearer " + secondAccess &&
    path !== "/api/v1/workspaces/sahya"
  ) {
    if (path === "/auth/v1/user") return res.end(JSON.stringify(secondUser));
    if (path === "/rest/v1/profiles")
      return res.end(JSON.stringify({ display_name: "Second reviewer" }));
    if (path === "/api/v1/workspaces")
      return res.end(JSON.stringify([secondWorkspace]));
    if (path === "/api/v1/workspaces/" + secondWorkspace.id + "/dashboard")
      return res.end(
        JSON.stringify({
          metrics: {
            active: 1,
            statuses: { open: 1 },
            priorities: { normal: 1 },
            amounts: { INR: "900" },
          },
          recent_cases: [
            {
              id: randomUUID(),
              title: "Private second invoice",
              reference: "B1",
              buyer_name: "Second buyer",
              currency: "INR",
              disputed_amount: "900",
              priority: "normal",
              status: "open",
              updated_at: new Date().toISOString(),
            },
          ],
          activity: [],
        }),
      );
    res.statusCode = 403;
    return res.end("{}");
  }
  if (
    req.headers.authorization !== "Bearer " + access &&
    req.headers.authorization !== "Bearer " + secondAccess
  ) {
    res.statusCode = 401;
    return res.end("{}");
  }
  if (path === "/auth/v1/user") return res.end(JSON.stringify(user));
  if (
    path === "/api/v1/workspaces/sahya" &&
    process.env.SILORA_LOCAL_PIPELINE !== "1"
  ) {
    if (req.method !== "GET") {
      res.statusCode = 405;
      return res.end("{}");
    }
    return res.end(readFileSync("src/features/study/book.json"));
  }
  if (path === "/api/v1/workspaces") {
    if (state.internalFailure) {
      res.setHeader("X-Request-ID", "10000000-0000-4000-8000-000000000005");
      res.setHeader("Access-Control-Expose-Headers", "X-Request-ID");
      res.statusCode = 500;
      return res.end(JSON.stringify({ detail: "private database exception" }));
    }
    if (state.failListing) {
      res.statusCode = 503;
      return res.end(JSON.stringify({ detail: "Temporary outage" }));
    }
    return res.end(
      JSON.stringify(
        state.hasWorkspace ? [{ ...workspace, has_cases: state.hasCases }] : [],
      ),
    );
  }
  if (state.hasWorkspace && path === "/api/v1/workspaces/" + workspace.id)
    return res.end(JSON.stringify(workspace));
  if (path === "/api/v1/workspaces/" + workspace.id + "/members")
    return res.end("[]");
  if (path === "/api/v1/workspaces/" + workspace.id + "/activity")
    return res.end(
      JSON.stringify({ items: [], page: 1, total: 0, page_size: 20 }),
    );
  if (path === "/api/v1/workspaces/" + workspace.id + "/dashboard")
    return res.end(
      JSON.stringify({
        metrics: { active: 0, statuses: {}, priorities: {}, amounts: {} },
        recent_cases: [],
        activity: [],
      }),
    );
  if (
    process.env.SILORA_LOCAL_PIPELINE === "1" &&
    (path?.startsWith("/api/v1/workspaces/" + workspace.id + "/") ||
      path === "/api/v1/workspaces/sahya")
  ) {
    const actor = "10000000-0000-4000-8000-000000000001";
    if (path.endsWith("/cases/" + actor))
      return res.end(
        JSON.stringify({
          id: actor,
          title: "Synthetic review",
          reference: "A1",
          currency: "INR",
          disputed_amount: "11800",
          priority: "normal",
          status: "open",
          updated_at: new Date().toISOString(),
        }),
      );
    if (path.endsWith("/activity"))
      return res.end(
        JSON.stringify({ items: [], page: 1, total: 0, page_size: 15 }),
      );
    const upstream = forward(
      {
        hostname: "127.0.0.1",
        port: 55440,
        path: req.url!.replace(workspace.id, actor),
        method: req.method,
        headers: req.headers,
      },
      (reply) => {
        res.statusCode = reply.statusCode!;
        console.log(req.method, path.split("/").at(-1), res.statusCode);
        if (reply.headers["content-type"])
          res.setHeader("Content-Type", reply.headers["content-type"]);
        reply.pipe(res);
      },
    );
    upstream.on("error", () => {
      res.statusCode = 503;
      res.end("{}");
    });
    return req.pipe(upstream);
  }
  if (path === "/rest/v1/profiles")
    return res.end(JSON.stringify({ display_name: "Synthetic profile" }));
  if (path === "/auth/v1/logout") {
    res.statusCode = 204;
    return res.end();
  }
  res.statusCode = 404;
  res.end("{}");
});
export function installAccountFixture() {
  test.beforeAll(async () => {
    await new Promise<void>((resolve, reject) => {
      fixture.once("error", reject);
      fixture.listen(55439, "127.0.0.1", resolve);
    });
  });
  test.afterAll(() => {
    fixture.close();
  });
  test.beforeEach(() => {
    state.hasCases = false;
    state.hasWorkspace = true;
    state.rejectCode = false;
    state.providerEnabled = true;
    state.failListing = false;
    state.internalFailure = false;
  });
}
