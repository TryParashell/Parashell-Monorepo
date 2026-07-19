import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  createStartupResumableStorage,
  type ResumableClientStorage,
} from "../../lib/resumable-client-storage.js";

function createMemoryStorage(initial: string | null = null): {
  storage: ResumableClientStorage;
  current: () => string | null;
} {
  let streamId = initial;
  return {
    storage: {
      getStreamId: () => streamId,
      setStreamId: (id) => {
        streamId = id;
      },
      clear: () => {
        streamId = null;
      },
    },
    current: () => streamId,
  };
}

describe("startup resumable storage", () => {
  it("does not expose a stream created after the startup check", () => {
    const memory = createMemoryStorage();
    const storage = createStartupResumableStorage(memory.storage);

    assert.equal(storage.getStreamId(), null);
    storage.setStreamId("live-stream");

    assert.equal(memory.current(), "live-stream");
    assert.equal(storage.getStreamId(), null);
  });

  it("does not expose a live stream received before the startup check", () => {
    const memory = createMemoryStorage();
    const storage = createStartupResumableStorage(memory.storage);

    storage.setStreamId("live-stream");

    assert.equal(memory.current(), "live-stream");
    assert.equal(storage.getStreamId(), null);
  });

  it("exposes a stream that was pending when the page runtime started", () => {
    const memory = createMemoryStorage("pending-stream");
    const storage = createStartupResumableStorage(memory.storage);

    assert.equal(storage.getStreamId(), "pending-stream");
    assert.equal(storage.getStreamId(), "pending-stream");
  });

  it("clears both the startup candidate and persisted stream", () => {
    const memory = createMemoryStorage("pending-stream");
    const storage = createStartupResumableStorage(memory.storage);

    assert.equal(storage.getStreamId(), "pending-stream");
    storage.clear();

    assert.equal(storage.getStreamId(), null);
    assert.equal(memory.current(), null);
  });
});
