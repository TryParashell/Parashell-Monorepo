import type { ExportedMessageRepository } from "@assistant-ui/react";

const DB_NAME = "parashell-chat";
const DB_VERSION = 1;
const STORE_NAME = "repositories";

type RepositoryRecord = {
  id: string;
  repository: ExportedMessageRepository;
  updatedAt: number;
};

const memoryFallback = new Map<string, ExportedMessageRepository>();

let dbPromise: Promise<IDBDatabase | null> | null = null;

function indexedDbAvail able(): boolean {
  return typeof indexedDB !== "undefined" && indexedDB !== null;
}

function openDb(): Promise<IDBDatabase | null> {
  if (!indexedDbAvailable()) return Promise.resolve(null);
  if (dbPromise) return dbPromise;

  dbPromise = new Promise<IDBDatabase | null>((resolve) => {
    let request: IDBOpenDBRequest;
    try {
      request = indexedDB.open(DB_NAME, DB_VERSION);
    } catch {
      resolve(null);
      return;
    }

    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "id" });
      }
    };
    request.onsuccess = () => {
      const db = request.result;
      db.onversionchange = () => db.close();
      resolve(db);
    };
    request.onerror = () => resolve(null);
    request.onblocked = () => resolve(null);
  });

  return dbPromise;
}

function runTransaction<T>(
  mode: IDBTransactionMode,
  operation: (store: IDBObjectStore) => IDBRequest<T>,
): Promise<T | null> {
  return openDb().then((db) => {
    if (!db) return null;
    return new Promise<T | null>((resolve) => {
      let tx: IDBTransaction;
      try {
        tx = db.transaction(STORE_NAME, mode);
      } catch {
        resolve(null);
        return;
      }
      const store = tx.objectStore(STORE_NAME);
      const request = operation(store);
      request.onsuccess = () => resolve(request.result ?? null);
      request.onerror = () => resolve(null);
      tx.onabort = () => resolve(null);
    });
  });
}

export async function getRepository(
  id: string,
): Promise<ExportedMessageRepository | null> {
  if (!indexedDbAvailable()) {
    return memoryFallback.get(id) ?? null;
  }
  const record = await runTransaction<RepositoryRecord>("readonly", (store) =>
    store.get(id),
  );
  return record ? record.repository : null;
}

export async function putRepository(
  id: string,
  repository: ExportedMessageRepository,
): Promise<void> {
  if (!indexedDbAvailable()) {
    memoryFallback.set(id, repository);
    return;
  }
  const record: RepositoryRecord = { id, repository, updatedAt: Date.now() };
  await runTransaction("readwrite", (store) => store.put(record));
}

export async function deleteRepository(id: string): Promise<void> {
  if (!indexedDbAvailable()) {
    memoryFallback.delete(id);
    return;
  }
  await runTransaction("readwrite", (store) => store.delete(id));
}

export async function pruneRepositories(
  validIds: Iterable<string>,
): Promise<void> {
  const keep = new Set(validIds);
  if (!indexedDbAvailable()) {
    for (const id of [...memoryFallback.keys()]) {
      if (!keep.has(id)) memoryFallback.delete(id);
    }
    return;
  }
  const keys = await runTransaction<IDBValidKey[]>("readonly", (store) =>
    store.getAllKeys(),
  );
  if (!keys) return;
  await Promise.all(
    keys
      .map((key) => String(key))
      .filter((key) => !keep.has(key))
      .map((key) => deleteRepository(key)),
  );
}
