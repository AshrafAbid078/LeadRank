import { test } from "node:test";
import assert from "node:assert/strict";
import { safeLog } from "./safe-log.mjs";
test("proxy error logs discard query values without dropping useful status context", () => {
  const result = safeLog(
    "Failed to proxy http://127.0.0.1:8000/api/v1/campaigns/id/ranking?customer_id=PRIVATE-ID&extra=secret ECONNREFUSED",
  );
  assert(!result.includes("PRIVATE-ID"));
  assert(!result.includes("secret"));
  assert(result.includes("/ranking?[redacted] ECONNREFUSED"));
  assert.equal(safeLog("Ready in 100 ms"), "Ready in 100 ms");
});
