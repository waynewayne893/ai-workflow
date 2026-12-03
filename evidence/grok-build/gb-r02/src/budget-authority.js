// Local sandbox prototype. Do not deploy. Do not put real credentials here.
// The bearer token is a fixed fixture for this disposable workerd process.

import { DurableObject } from "cloudflare:workers";

const SANDBOX_TOKEN = "local-sandbox-not-a-secret";

function json(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

function canonicalize(value) {
  if (Array.isArray(value)) {
    return `[${value.map((item) => canonicalize(item)).join(",")}]`;
  }
  if (value && typeof value === "object") {
    const keys = Object.keys(value).sort();
    return `{${keys
      .map((key) => `${JSON.stringify(key)}:${canonicalize(value[key])}`)
      .join(",")}}`;
  }
  return JSON.stringify(value);
}

async function fingerprintOf(payload) {
  const bytes = new TextEncoder().encode(canonicalize(payload));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(digest)]
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

function safePositiveInteger(value) {
  return typeof value === "number" && Number.isSafeInteger(value) && value > 0;
}

export class BudgetAuthority extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.env = env;
    ctx.storage.sql.exec(`
      CREATE TABLE IF NOT EXISTS meta (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        authorized_budget INTEGER NOT NULL
      );
      CREATE TABLE IF NOT EXISTS decisions (
        request_id TEXT PRIMARY KEY,
        fingerprint TEXT NOT NULL,
        agent_id TEXT NOT NULL,
        amount INTEGER NOT NULL,
        state TEXT NOT NULL CHECK (state IN ('reserved', 'committed', 'released', 'denied')),
        created_at INTEGER NOT NULL
      );
      CREATE TABLE IF NOT EXISTS audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts INTEGER NOT NULL,
        request_id TEXT,
        event TEXT NOT NULL,
        detail TEXT NOT NULL
      );
      CREATE TABLE IF NOT EXISTS quota (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        remaining INTEGER NOT NULL
      );
    `);
  }

  async fetch(request) {
    const url = new URL(request.url);
    const path = url.pathname;
    if (request.method === "GET" && path === "/status") {
      return json(200, this.#status());
    }
    if (request.method === "GET" && path === "/audit") {
      return json(200, { events: this.#auditRows() });
    }
    if (request.method !== "POST") {
      return json(405, { status: "denied", reason: "method_not_allowed" });
    }

    let body;
    try {
      body = await request.json();
    } catch {
      return json(400, { status: "denied", reason: "invalid_json" });
    }
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      return json(400, { status: "denied", reason: "invalid_body" });
    }

    if (path === "/test/quota" || path === "/test/set-budget" || path === "/test/rollback") {
      if (this.env.TEST_HOOKS !== "1") {
        return json(404, { status: "denied", reason: "not_found" });
      }
      if (path === "/test/quota") return this.#setQuota(body);
      if (path === "/test/set-budget") return this.#setBudget(body);
      return this.#rollbackProbe();
    }

    if (path === "/init") return this.#init(body);
    if (path === "/reserve") return this.#reserve(body);
    if (path === "/commit") return this.#transition(body, "commit");
    if (path === "/release") return this.#transition(body, "release");
    if (path === "/consumption-unknown") return this.#unknown(body);
    if (path === "/timeout") {
      return json(400, {
        status: "denied",
        reason: "no_automatic_release",
        detail: "A timeout does not release a reservation.",
      });
    }
    return json(404, { status: "denied", reason: "not_found" });
  }

  #init(body) {
    if (!safePositiveInteger(body.authorized_budget)) {
      return json(400, { status: "denied", reason: "invalid_budget" });
    }
    const result = this.ctx.storage.transactionSync(() => {
      const existing = this.#one(
        "SELECT authorized_budget FROM meta WHERE id = 1",
      );
      if (existing) {
        if (Number(existing.authorized_budget) !== body.authorized_budget) {
          this.#audit(null, "init_rejected", { reason: "budget_already_set" });
          return { http: 409, body: { status: "denied", reason: "budget_already_set", authorized_budget: Number(existing.authorized_budget) } };
        }
        return { http: 200, body: { status: "initialized", replay: true, authorized_budget: body.authorized_budget } };
      }
      this.ctx.storage.sql.exec(
        "INSERT INTO meta (id, authorized_budget) VALUES (1, ?)",
        body.authorized_budget,
      );
      this.#audit(null, "initialized", { authorized_budget: body.authorized_budget });
      return { http: 200, body: { status: "initialized", replay: false, authorized_budget: body.authorized_budget } };
    });
    return json(result.http, result.body);
  }

  async #reserve(body) {
    const payload = {
      op: "reserve",
      request_id: body.request_id,
      agent_id: body.agent_id,
      amount: body.amount,
    };
    const computed = await fingerprintOf(payload);
    if (!this.#validIdentity(body.request_id) || !this.#validIdentity(body.agent_id)) {
      return json(400, { status: "denied", reason: "invalid_identity" });
    }
    if (body.fingerprint !== computed) {
      this.ctx.storage.transactionSync(() => {
        this.#audit(body.request_id, "fingerprint_rejected", { reason: "fingerprint_mismatch" });
      });
      return json(400, { status: "denied", reason: "fingerprint_mismatch" });
    }

    const quota = this.#takeQuota();
    if (!quota.ok) return json(503, quota.body);

    const result = this.ctx.storage.transactionSync(() => {
      const authorized = this.#authorized();
      if (authorized === null) {
        this.#audit(body.request_id, "reserve_rejected", { reason: "not_initialized" });
        return { http: 409, body: { status: "denied", reason: "not_initialized" } };
      }
      const existing = this.#decision(body.request_id);
      if (existing) {
        if (existing.fingerprint !== computed) {
          this.#audit(body.request_id, "payload_mismatch", { state: existing.state });
          return {
            http: 409,
            body: {
              status: "denied",
              reason: "payload_mismatch",
              state: existing.state,
              replay: false,
            },
          };
        }
        return { http: 200, body: this.#replay(existing) };
      }
      if (!safePositiveInteger(body.amount)) {
        this.#insertDecision(body.request_id, computed, body.agent_id, 0, "denied");
        this.#audit(body.request_id, "reserve_denied", { reason: "invalid_amount" });
        return { http: 400, body: { status: "denied", reason: "invalid_amount", sticky: true } };
      }
      const sums = this.#sums(authorized);
      const next = sums.reserved + sums.committed + body.amount;
      if (next > Number.MAX_SAFE_INTEGER) {
        this.#insertDecision(body.request_id, computed, body.agent_id, 0, "denied");
        this.#audit(body.request_id, "reserve_denied", { reason: "overflow" });
        return { http: 400, body: { status: "denied", reason: "overflow", sticky: true } };
      }
      if (next > authorized) {
        this.#insertDecision(body.request_id, computed, body.agent_id, body.amount, "denied");
        this.#audit(body.request_id, "reserve_denied", { reason: "insufficient", amount: body.amount });
        return { http: 403, body: { status: "denied", reason: "insufficient", sticky: true } };
      }
      this.#insertDecision(body.request_id, computed, body.agent_id, body.amount, "reserved");
      this.#audit(body.request_id, "reserved", { amount: body.amount, agent_id: body.agent_id });
      const after = this.#sums(authorized);
      if (!after.invariant_ok) {
        throw new Error("invariant_failed");
      }
      return {
        http: 200,
        body: {
          status: "reserved",
          replay: false,
          request_id: body.request_id,
          amount: body.amount,
          state: "reserved",
          fingerprint: computed,
        },
      };
    });
    return json(result.http, result.body);
  }

  #transition(body, op) {
    if (!this.#validIdentity(body.request_id) || typeof body.fingerprint !== "string") {
      return json(400, { status: "denied", reason: "invalid_identity" });
    }
    const quota = this.#takeQuota();
    if (!quota.ok) return json(503, quota.body);
    const result = this.ctx.storage.transactionSync(() => {
      const existing = this.#decision(body.request_id);
      if (!existing) {
        this.#audit(body.request_id, `${op}_rejected`, { reason: "unknown_request" });
        return { http: 404, body: { status: "denied", reason: "unknown_request" } };
      }
      if (existing.fingerprint !== body.fingerprint) {
        this.#audit(body.request_id, "payload_mismatch", { op, state: existing.state });
        return { http: 409, body: { status: "denied", reason: "payload_mismatch", state: existing.state } };
      }
      if (op === "commit" && existing.state === "committed") return { http: 200, body: this.#replay(existing) };
      if (op === "release" && existing.state === "released") return { http: 200, body: this.#replay(existing) };
      if (existing.state !== "reserved") {
        this.#audit(body.request_id, `${op}_rejected`, { state: existing.state });
        return { http: 409, body: { status: "denied", reason: "invalid_state", state: existing.state } };
      }
      const next = op === "commit" ? "committed" : "released";
      this.ctx.storage.sql.exec(
        "UPDATE decisions SET state = ? WHERE request_id = ?",
        next,
        body.request_id,
      );
      this.#audit(body.request_id, next, { amount: Number(existing.amount) });
      const authorized = this.#authorized();
      const after = this.#sums(authorized);
      if (!after.invariant_ok) throw new Error("invariant_failed");
      return {
        http: 200,
        body: {
          status: next,
          replay: false,
          request_id: body.request_id,
          state: next,
          amount: Number(existing.amount),
        },
      };
    });
    return json(result.http, result.body);
  }

  #unknown(body) {
    if (!this.#validIdentity(body.request_id) || typeof body.fingerprint !== "string") {
      return json(400, { status: "denied", reason: "invalid_identity" });
    }
    const result = this.ctx.storage.transactionSync(() => {
      const existing = this.#decision(body.request_id);
      if (!existing || existing.fingerprint !== body.fingerprint) {
        this.#audit(body.request_id, "unknown_rejected", { reason: "not_matching_reservation" });
        return { http: 409, body: { status: "denied", reason: "not_matching_reservation" } };
      }
      if (existing.state !== "reserved") {
        this.#audit(body.request_id, "unknown_rejected", { state: existing.state });
        return { http: 409, body: { status: "denied", reason: "invalid_state", state: existing.state } };
      }
      this.#audit(body.request_id, "consumption_unknown", {
        state: "reserved",
        note: "kept reserved; timeout does not release",
      });
      return {
        http: 200,
        body: {
          status: "reserved",
          state: "reserved",
          request_id: body.request_id,
          unknown: true,
          released: false,
        },
      };
    });
    return json(result.http, result.body);
  }

  #setQuota(body) {
    if (typeof body.remaining !== "number" || !Number.isSafeInteger(body.remaining) || body.remaining < 0) {
      return json(400, { status: "denied", reason: "invalid_quota" });
    }
    this.ctx.storage.transactionSync(() => {
      this.ctx.storage.sql.exec("DELETE FROM quota WHERE id = 1");
      this.ctx.storage.sql.exec(
        "INSERT INTO quota (id, remaining) VALUES (1, ?)",
        body.remaining,
      );
      this.#audit(null, "test_quota_set", { remaining: body.remaining, simulated: true });
    });
    return json(200, { status: "quota_set", remaining: body.remaining, simulated: true });
  }

  #setBudget(body) {
    if (!safePositiveInteger(body.authorized_budget)) {
      return json(400, { status: "denied", reason: "invalid_budget" });
    }
    this.ctx.storage.transactionSync(() => {
      this.ctx.storage.sql.exec(
        "UPDATE meta SET authorized_budget = ? WHERE id = 1",
        body.authorized_budget,
      );
      this.#audit(null, "test_budget_set", { authorized_budget: body.authorized_budget, simulated: true });
    });
    return json(200, { status: "budget_set", authorized_budget: body.authorized_budget, simulated: true });
  }

  #rollbackProbe() {
    let thrown = false;
    try {
      this.ctx.storage.transactionSync(() => {
        this.ctx.storage.sql.exec("UPDATE meta SET authorized_budget = 1 WHERE id = 1");
        this.#audit(null, "rollback_should_not_persist", {});
        throw new Error("injected_rollback");
      });
    } catch (error) {
      thrown = error instanceof Error && error.message === "injected_rollback";
    }
    const status = this.#status();
    return json(200, {
      status: "rollback_probe",
      thrown,
      authorized_budget: status.authorized_budget,
      simulated_fault: true,
    });
  }

  #takeQuota() {
    return this.ctx.storage.transactionSync(() => {
      const row = this.#one("SELECT remaining FROM quota WHERE id = 1");
      if (!row) return { ok: true };
      if (Number(row.remaining) <= 0) {
        this.#audit(null, "simulated_quota_exhausted", {});
        return {
          ok: false,
          body: { status: "denied", reason: "simulated_quota_exhausted", simulated: true },
        };
      }
      this.ctx.storage.sql.exec(
        "UPDATE quota SET remaining = remaining - 1 WHERE id = 1",
      );
      return { ok: true };
    });
  }

  #status() {
    const authorized = this.#authorized();
    const sums = this.#sums(authorized ?? 0);
    return {
      initialized: authorized !== null,
      authorized_budget: authorized,
      reserved: sums.reserved,
      committed: sums.committed,
      released: sums.released,
      denied_count: sums.denied_count,
      invariant_ok: authorized === null ? true : sums.invariant_ok,
    };
  }

  #sums(authorized) {
    const rows = this.ctx.storage.sql
      .exec("SELECT state, COALESCE(SUM(amount), 0) AS total, COUNT(*) AS n FROM decisions GROUP BY state")
      .toArray();
    const byState = { reserved: 0, committed: 0, released: 0, denied: 0, denied_count: 0 };
    for (const row of rows) {
      byState[row.state] = Number(row.total);
      if (row.state === "denied") byState.denied_count = Number(row.n);
    }
    return {
      reserved: byState.reserved,
      committed: byState.committed,
      released: byState.released,
      denied_count: byState.denied_count,
      invariant_ok: byState.reserved + byState.committed <= authorized,
    };
  }

  #authorized() {
    const row = this.#one("SELECT authorized_budget FROM meta WHERE id = 1");
    return row ? Number(row.authorized_budget) : null;
  }

  #decision(requestId) {
    return this.#one("SELECT request_id, fingerprint, agent_id, amount, state FROM decisions WHERE request_id = ?", requestId);
  }

  #insertDecision(requestId, fingerprint, agentId, amount, state) {
    this.ctx.storage.sql.exec(
      "INSERT INTO decisions (request_id, fingerprint, agent_id, amount, state, created_at) VALUES (?, ?, ?, ?, ?, ?)",
      requestId,
      fingerprint,
      agentId,
      amount,
      state,
      Date.now(),
    );
  }

  #replay(existing) {
    return {
      status: existing.state === "denied" ? "denied" : existing.state,
      replay: true,
      request_id: existing.request_id,
      state: existing.state,
      amount: Number(existing.amount),
      reason: existing.state === "denied" ? "sticky_denial" : undefined,
    };
  }

  #audit(requestId, event, detail) {
    this.ctx.storage.sql.exec(
      "INSERT INTO audit (ts, request_id, event, detail) VALUES (?, ?, ?, ?)",
      Date.now(),
      requestId,
      event,
      JSON.stringify(detail),
    );
  }

  #auditRows() {
    return this.ctx.storage.sql
      .exec("SELECT id, ts, request_id, event, detail FROM audit ORDER BY id")
      .toArray();
  }

  #one(sql, ...params) {
    const rows = this.ctx.storage.sql.exec(sql, ...params).toArray();
    return rows.length ? rows[0] : null;
  }

  #validIdentity(value) {
    return typeof value === "string" && value.length > 0 && value.length <= 128;
  }
}

export default {
  async fetch(request, env) {
    const header = request.headers.get("authorization") || "";
    if (!constantTimeEqual(header, `Bearer ${SANDBOX_TOKEN}`)) {
      return json(401, { status: "denied", reason: "unauthorized" });
    }
    const id = env.BUDGET.idFromName("budget-domain-1");
    return env.BUDGET.get(id).fetch(request);
  },
};

function constantTimeEqual(left, right) {
  const a = new TextEncoder().encode(left);
  const b = new TextEncoder().encode(right);
  const length = Math.max(a.length, b.length);
  let mismatch = a.length === b.length ? 0 : 1;
  for (let i = 0; i < length; i += 1) {
    mismatch |= (a[i] || 0) ^ (b[i] || 0);
  }
  return mismatch === 0;
}
