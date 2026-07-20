import { describe, it } from "node:test";
import assert from "node:assert/strict";

import {
  resolveStreamingStatus,
  statusAllowsBody,
} from "../../lib/http-response";

describe("statusAllowsBody", () => {
  it("rejects null-body statuses", () => {
    for (const status of [101, 204, 205, 304]) {
      assert.equal(statusAllowsBody(status), false);
    }
  });

  it("allows normal statuses", () => {
    for (const status of [200, 201, 400, 401, 500]) {
      assert.equal(statusAllowsBody(status), true);
    }
  });
});

describe("resolveStreamingStatus", () => {
  it("coerces null-body statuses to 200 so a stream body is legal", () => {
    for (const status of [101, 204, 205, 304]) {
      assert.equal(resolveStreamingStatus(status), 200);
    }
  });

  it("preserves body-allowed statuses", () => {
    assert.equal(resolveStreamingStatus(200), 200);
    assert.equal(resolveStreamingStatus(500), 500);
  });

  it("defaults to 200 for undefined or non-finite input", () => {
    assert.equal(resolveStreamingStatus(undefined), 200);
    assert.equal(resolveStreamingStatus(Number.NaN), 200);
  });
});
