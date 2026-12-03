import { appendFileSync, mkdirSync, rmSync } from "node:fs";
import { Miniflare } from "miniflare";

const TOKEN = "local-sandbox-not-a-secret";
const SCRIPT = "/tmp/gb-r02-sandbox/src/budget-authority.js";
const LOG = "/tmp/gb-r02-sandbox/logs/runtime-tests.jsonl";

mkdirSync("/tmp/gb-r02-sandbox/logs", { recursive: true });
rmSync(LOG, { force: true });

const results = [];

function log(entry) {
  appendFileSync(LOG, `${JSON.stringify(entry)}\n`);
}

function record(id, passed, detail) {
  const entry = { id, passed: Boolean(passed), detail };
  results.push(entry);
  log({ kind: "result", ...entry });
  console.log(`${passed ? "PASS" : "FAIL"} ${id}`);
}

function canonicalize(value) {
  if (Array.isArray(value)) return `[${value.map((item) => canonicalize(item)).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.keys(value)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${canonicalize(value[key])}`)
      .join(",")}}`;
  }
  return JSON.stringify(value);
}

async function fingerprintOf(payload) {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(canonicalize(payload)),
  );
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

function start(persistDir) {
  rmSync(persistDir, { recursive: true, force: true });
  return new Miniflare({
    modules: true,
    scriptPath: SCRIPT,
    compatibilityDate: "2026-07-01",
    durableObjects: { BUDGET: { className: "BudgetAuthority", useSQLite: true } },
    durableObjectsPersist: persistDir,
    bindings: { TEST_HOOKS: "1" },
  });
}

async function call(mf, path, body, { auth = true } = {}) {
  const headers = { "content-type": "application/json" };
  if (auth) headers.authorization = `Bearer ${TOKEN}`;
  const response = await mf.dispatchFetch(`http://127.0.0.1${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  let parsed;
  try {
    parsed = JSON.parse(text);
  } catch {
    parsed = { raw: text };
  }
  const entry = { kind: "http", path, status: response.status, body: parsed };
  log(entry);
  return entry;
}

function maySpend(response) {
  return response.status === 200 && response.body.status === "reserved" && response.body.replay !== true
    ? { spent: false, grant: true }
    : { spent: false, grant: false };
}

async function reserveBody(agent, requestId, amount) {
  const payload = { op: "reserve", request_id: requestId, agent_id: agent, amount };
  return { ...payload, fingerprint: await fingerprintOf(payload) };
}

async function main() {
  const persist = "/tmp/gb-r02-sandbox/persist/main";
  const mf = start(persist);

  const unauth = await call(mf, "/reserve", { op: "reserve" }, { auth: false });
  const before = await call(mf, "/status");
  record(
    "RT-AUTH",
    unauth.status === 401 && unauth.body.reason === "unauthorized" && before.body.initialized === false,
    { unauth, before, maySpend: maySpend(unauth) },
  );

  const badInit = await call(mf, "/init", { authorized_budget: -5 });
  const init = await call(mf, "/init", { authorized_budget: 50 });
  const initReplay = await call(mf, "/init", { authorized_budget: 50 });
  const initConflict = await call(mf, "/init", { authorized_budget: 80 });
  const afterInit = await call(mf, "/status");
  record(
    "RT-INIT",
    badInit.status === 400 &&
      init.status === 200 &&
      init.body.replay === false &&
      initReplay.body.replay === true &&
      initConflict.status === 409 &&
      afterInit.body.authorized_budget === 50 &&
      afterInit.body.invariant_ok === true,
    { badInit, init, initReplay, initConflict, afterInit },
  );

  const auditBefore = await call(mf, "/audit");
  await call(mf, "/status");
  const auditAfter = await call(mf, "/audit");
  record(
    "RT-STATUS-READONLY",
    auditBefore.body.events.length === auditAfter.body.events.length,
    { before: auditBefore.body.events.length, after: auditAfter.body.events.length },
  );

  const firstPayload = await reserveBody("agent-a", "lost-1", 4);
  const first = await call(mf, "/reserve", firstPayload);
  const discarded = { dropped: true };
  const retry = await call(mf, "/reserve", firstPayload);
  const statusAfterRetry = await call(mf, "/status");
  record(
    "RT-LOST-RESPONSE",
    first.body.status === "reserved" &&
      first.body.replay === false &&
      discarded.dropped === true &&
      retry.body.replay === true &&
      retry.body.state === "reserved" &&
      statusAfterRetry.body.reserved === 4 &&
      statusAfterRetry.body.invariant_ok === true,
    { first, retry, statusAfterRetry },
  );

  const mismatch = await call(mf, "/reserve", await reserveBody("agent-a", "lost-1", 9));
  const statusAfterMismatch = await call(mf, "/status");
  record(
    "RT-PAYLOAD-MISMATCH",
    mismatch.status === 409 &&
      mismatch.body.reason === "payload_mismatch" &&
      statusAfterMismatch.body.reserved === 4,
    { mismatch, statusAfterMismatch },
  );

  const commit = await call(mf, "/commit", { request_id: "lost-1", fingerprint: firstPayload.fingerprint });
  const commitAgain = await call(mf, "/commit", { request_id: "lost-1", fingerprint: firstPayload.fingerprint });
  const releaseCommitted = await call(mf, "/release", { request_id: "lost-1", fingerprint: firstPayload.fingerprint });
  const statusAfterCommit = await call(mf, "/status");
  record(
    "RT-COMMIT-ONCE",
    commit.body.status === "committed" &&
      commit.body.replay === false &&
      commitAgain.body.replay === true &&
      commitAgain.body.state === "committed" &&
      releaseCommitted.status === 409 &&
      statusAfterCommit.body.committed === 4 &&
      statusAfterCommit.body.reserved === 0,
    { commit, commitAgain, releaseCommitted, statusAfterCommit },
  );

  const releasePayload = await reserveBody("agent-b", "rel-1", 6);
  const reservedForRelease = await call(mf, "/reserve", releasePayload);
  const release = await call(mf, "/release", { request_id: "rel-1", fingerprint: releasePayload.fingerprint });
  const releaseAgain = await call(mf, "/release", { request_id: "rel-1", fingerprint: releasePayload.fingerprint });
  const statusAfterRelease = await call(mf, "/status");
  record(
    "RT-RELEASE-ONCE",
    reservedForRelease.body.status === "reserved" &&
      release.body.status === "released" &&
      releaseAgain.body.replay === true &&
      statusAfterRelease.body.committed === 4 &&
      statusAfterRelease.body.reserved === 0 &&
      statusAfterRelease.body.released === 6,
    { release, releaseAgain, statusAfterRelease },
  );

  const unknownPayload = await reserveBody("agent-c", "unk-1", 3);
  await call(mf, "/reserve", unknownPayload);
  const beforeUnknown = await call(mf, "/status");
  const unknown = await call(mf, "/consumption-unknown", { request_id: "unk-1", fingerprint: unknownPayload.fingerprint });
  const timeout = await call(mf, "/timeout", { request_id: "unk-1" });
  const afterUnknown = await call(mf, "/status");
  record(
    "RT-UNKNOWN-STAYS-RESERVED",
    unknown.body.state === "reserved" &&
      unknown.body.released === false &&
      timeout.status === 400 &&
      timeout.body.reason === "no_automatic_release" &&
      afterUnknown.body.reserved === beforeUnknown.body.reserved &&
      afterUnknown.body.committed === beforeUnknown.body.committed &&
      afterUnknown.body.invariant_ok === true,
    { unknown, timeout, beforeUnknown, afterUnknown },
  );

  const sameKeyPayload = await reserveBody("agent-d", "same-key", 5);
  const sameKeyResponses = await Promise.all(
    Array.from({ length: 30 }, () => call(mf, "/reserve", sameKeyPayload)),
  );
  const originals = sameKeyResponses.filter((item) => item.body.replay === false && item.body.status === "reserved");
  const replays = sameKeyResponses.filter((item) => item.body.replay === true && item.body.state === "reserved");
  const afterSame = await call(mf, "/status");
  record(
    "RT-SAME-KEY-CONCURRENT",
    originals.length === 1 && replays.length === 29 && afterSame.body.reserved === 8 && afterSame.body.invariant_ok === true,
    { originals: originals.length, replays: replays.length, reserved: afterSame.body.reserved, committed: afterSame.body.committed },
  );

  const usedBeforeBurst = afterSame.body.reserved + afterSame.body.committed;
  const available = afterSame.body.authorized_budget - usedBeforeBurst;
  const burstPayloads = await Promise.all(
    Array.from({ length: available + 25 }, (_, index) => reserveBody("burst", `burst-${index}`, 1)),
  );
  const burst = await Promise.all(burstPayloads.map((payload) => call(mf, "/reserve", payload)));
  const burstReserved = burst.filter((item) => item.body.status === "reserved" && item.body.replay === false);
  const burstDenied = burst.filter((item) => item.body.reason === "insufficient");
  const afterBurst = await call(mf, "/status");
  record(
    "RT-CONCURRENT-CAP",
    burstReserved.length === available &&
      burstDenied.length === 25 &&
      afterBurst.body.reserved + afterBurst.body.committed === afterBurst.body.authorized_budget &&
      afterBurst.body.invariant_ok === true,
    { available, reservedGrants: burstReserved.length, denied: burstDenied.length, status: afterBurst.body },
  );

  const denied = burstDenied[0];
  const deniedRequest = burstPayloads.find((item) => item.request_id === denied.body.request_id || item.fingerprint);
  const deniedPayload = burst.find((item) => item.body.reason === "insufficient");
  const deniedId = burstPayloads[burst.findIndex((item) => item.body.reason === "insufficient")];
  const raised = await call(mf, "/test/set-budget", { authorized_budget: 1000 });
  const sticky = await call(mf, "/reserve", deniedId);
  const freshAfterRaise = await call(mf, "/reserve", await reserveBody("agent-e", "fresh-after-raise", 1));
  record(
    "RT-STICKY-DENIAL",
    raised.body.simulated === true &&
      sticky.body.replay === true &&
      sticky.body.state === "denied" &&
      sticky.body.reason === "sticky_denial" &&
      freshAfterRaise.body.status === "reserved",
    { raised, sticky, freshAfterRaise },
  );

  const invalidCases = [-1, 0, 1.5, true, "10"];
  const invalidResults = [];
  for (const amount of invalidCases) {
    const requestId = `bad-${String(amount)}`;
    const payload = {
      op: "reserve",
      request_id: requestId,
      agent_id: "agent-f",
      amount,
      fingerprint: await fingerprintOf({ op: "reserve", request_id: requestId, agent_id: "agent-f", amount }),
    };
    const firstTry = await call(mf, "/reserve", payload);
    const secondTry = await call(mf, "/reserve", payload);
    invalidResults.push({ amount, first: firstTry.body, second: secondTry.body, secondStatus: secondTry.status });
  }
  const statusAfterInvalid = await call(mf, "/status");
  record(
    "RT-INVALID-PARAMS",
    invalidResults.every((item) => item.first.reason === "invalid_amount" && item.first.sticky === true) &&
      invalidResults.every((item) => item.second.replay === true && item.second.state === "denied") &&
      statusAfterInvalid.body.invariant_ok === true,
    { invalidResults, status: statusAfterInvalid.body },
  );

  const beforeQuota = await call(mf, "/status");
  const quota = await call(mf, "/test/quota", { remaining: 0 });
  const blocked = await call(mf, "/reserve", await reserveBody("agent-g", "quota-1", 1));
  const duringQuota = await call(mf, "/status");
  record(
    "RT-SIMULATED-QUOTA",
    quota.body.simulated === true &&
      blocked.status === 503 &&
      blocked.body.reason === "simulated_quota_exhausted" &&
      blocked.body.simulated === true &&
      duringQuota.body.reserved === beforeQuota.body.reserved &&
      duringQuota.body.committed === beforeQuota.body.committed,
    { quota, blocked, before: beforeQuota.body, during: duringQuota.body, note: "simulated application counter, not Cloudflare platform quota" },
  );

  await call(mf, "/test/quota", { remaining: 100 });
  const beforeRollback = await call(mf, "/status");
  const rollback = await call(mf, "/test/rollback", {});
  const afterRollback = await call(mf, "/status");
  const audit = await call(mf, "/audit");
  const rollbackPersisted = audit.body.events.some((event) => event.event === "rollback_should_not_persist");
  record(
    "RT-ROLLBACK",
    rollback.body.thrown === true &&
      afterRollback.body.authorized_budget === beforeRollback.body.authorized_budget &&
      rollbackPersisted === false &&
      afterRollback.body.invariant_ok === true,
    { rollback, before: beforeRollback.body.authorized_budget, after: afterRollback.body.authorized_budget },
  );

  const beforeRestart = await call(mf, "/status");
  await mf.dispose();
  const restarted = new Miniflare({
    modules: true,
    scriptPath: SCRIPT,
    compatibilityDate: "2026-07-01",
    durableObjects: { BUDGET: { className: "BudgetAuthority", useSQLite: true } },
    durableObjectsPersist: persist,
    bindings: { TEST_HOOKS: "1" },
  });
  const afterRestart = await call(restarted, "/status");
  record(
    "RT-RESTART",
    JSON.stringify(beforeRestart.body) === JSON.stringify(afterRestart.body),
    { beforeRestart: beforeRestart.body, afterRestart: afterRestart.body, scope: "local workerd process restart with file persistence; not a production isolate eviction" },
  );

  const events = (await call(restarted, "/audit")).body.events;
  const reservedEvents = events.filter((event) => event.event === "reserved").length;
  record(
    "RT-AUDIT",
    afterRestart.body.invariant_ok === true &&
      reservedEvents >= 1 &&
      events.every((event) => typeof event.event === "string" && typeof event.detail === "string"),
    { reservedEvents, auditEvents: events.length, status: afterRestart.body },
  );
  await restarted.dispose();

  const overflowPersist = "/tmp/gb-r02-sandbox/persist/overflow";
  const overflow = start(overflowPersist);
  const max = Number.MAX_SAFE_INTEGER;
  await call(overflow, "/init", { authorized_budget: max });
  const big = await call(overflow, "/reserve", await reserveBody("agent-h", "big", max - 1));
  const over = await call(overflow, "/reserve", await reserveBody("agent-h", "over", 2));
  const overStatus = await call(overflow, "/status");
  record(
    "RT-OVERFLOW",
    big.body.status === "reserved" &&
      over.body.reason === "overflow" &&
      over.body.sticky === true &&
      overStatus.body.reserved === max - 1 &&
      overStatus.body.invariant_ok === true,
    { big: big.body, over: over.body, reserved: overStatus.body.reserved },
  );
  await overflow.dispose();

  const downPersist = "/tmp/gb-r02-sandbox/persist/down";
  const down = start(downPersist);
  await call(down, "/init", { authorized_budget: 10 });
  await down.dispose();
  let unavailableError = null;
  try {
    await call(down, "/reserve", await reserveBody("agent-i", "down-1", 1));
  } catch (error) {
    unavailableError = error instanceof Error ? error.name : "unknown";
  }
  record(
    "RT-UNAVAILABLE",
    unavailableError !== null,
    { errorName: unavailableError, scope: "dispatch after local runtime dispose; not a production network outage" },
  );

  const failed = results.filter((item) => !item.passed);
  const summary = {
    executed: results.length,
    passed: results.length - failed.length,
    failed: failed.length,
    ids: results.map((item) => [item.id, item.passed]),
  };
  log({ kind: "summary", ...summary });
  console.log(JSON.stringify(summary, null, 2));
  if (failed.length) process.exit(1);
}

main().catch((error) => {
  log({ kind: "fatal", message: error instanceof Error ? error.stack : String(error) });
  console.error(error);
  process.exit(1);
});
