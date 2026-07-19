export type ResumableClientStorage = {
  getStreamId(): string | null;
  setStreamId(id: string): void;
  clear(): void;
};

export function createStartupResumableStorage(
  backing: ResumableClientStorage,
): ResumableClientStorage {
  let startupStreamId: string | null | undefined;

  return {
    getStreamId() {
      if (startupStreamId === undefined) {
        startupStreamId = backing.getStreamId();
      }
      return startupStreamId;
    },

    setStreamId(id) {
      if (startupStreamId === undefined) {
        startupStreamId = null;
      }
      backing.setStreamId(id);
    },

    clear() {
      startupStreamId = null;
      backing.clear();
    },
  };
}
