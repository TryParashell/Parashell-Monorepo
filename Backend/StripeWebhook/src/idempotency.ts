import { Firestore, Timestamp } from "@google-cloud/firestore";
import { loadConfig } from "./config.js";

let firestoreInstance: Firestore | null = null;

function getFirestore(): Firestore {
  if (firestoreInstance !== null) {
    return firestoreInstance;
  }

  const config = loadConfig();
  firestoreInstance = new Firestore({
    projectId: config.gcpProjectId,
    databaseId: config.firestoreDatabaseId,
    ignoreUndefinedProperties: true,
  });

  return firestoreInstance;
}

export async function claimEvent(
  eventId: string,
  eventType: string
): Promise<boolean> {
  const config = loadConfig();
  const db = getFirestore();
  const docRef = db.collection(config.idempotencyCollection).doc(eventId);
  const nowMs = Date.now();
  const expiresAt = Timestamp.fromMillis(
    nowMs + config.idempotencyTtlSeconds * 1000
  );

  return db.runTransaction(async (tx) => {
    const existing = await tx.get(docRef);
    if (existing.exists) {
      return false;
    }
    tx.create(docRef, {
      event_id: eventId,
      event_type: eventType,
      processed_at: Timestamp.fromMillis(nowMs),
      expires_at: expiresAt,
    });
    return true;
  });
}

export async function releaseEvent(eventId: string): Promise<void> {
  const config = loadConfig();
  const db = getFirestore();
  await db.collection(config.idempotencyCollection).doc(eventId).delete();
}

export function resetIdempotencyClient(): void {
  firestoreInstance = null;
}
