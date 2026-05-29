import { drizzle } from "drizzle-orm/postgres-js";
import type { PostgresJsDatabase } from "drizzle-orm/postgres-js";
import postgres from "postgres";
import * as schema from "@/lib/schema";
import { getSecret } from "@/lib/doppler";

let dbInstance: PostgresJsDatabase<typeof schema> | null = null;

export async function getDb(): Promise<PostgresJsDatabase<typeof schema>> {
  if (dbInstance) {
    return dbInstance;
  }

  const connectionString = await getSecret("DATABASE_URL");

  if (!connectionString) {
    throw new Error("DATABASE_URL is not set in Doppler or environment");
  }

  const client = postgres(connectionString, {
    prepare: false,
    connect_timeout: 10,
    idle_timeout: 20,
    max: 10,
    ssl: connectionString.includes("localhost") || connectionString.includes("127.0.0.1")
      ? false
      : "require",
  });

  dbInstance = drizzle(client, { schema });
  return dbInstance;
}
