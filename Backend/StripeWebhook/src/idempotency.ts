import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  PutCommand,
  DeleteCommand,
} from "@aws-sdk/lib-dynamodb";
import { ConditionalCheckFailedException } from "@aws-sdk/client-dynamodb";
import { loadConfig } from "./config.js";

let docClient: DynamoDBDocumentClient | null = null;

function getDocClient(): DynamoDBDocumentClient {
  if (docClient !== null) {
    return docClient;
  }

  const base = new DynamoDBClient({
    maxAttempts: 3,
  });

  docClient = DynamoDBDocumentClient.from(base, {
    marshallOptions: {
      removeUndefinedValues: true,
    },
  });

  return docClient;
}

export async function claimEvent(
  eventId: string,
  eventType: string
): Promise<boolean> {
  const config = loadConfig();
  const client = getDocClient();
  const nowSeconds = Math.floor(Date.now() / 1000);

  try {
    await client.send(
      new PutCommand({
        TableName: config.idempotencyTableName,
        Item: {
          event_id: eventId,
          event_type: eventType,
          processed_at: nowSeconds,
          expires_at: nowSeconds + config.idempotencyTtlSeconds,
        },
        ConditionExpression: "attribute_not_exists(event_id)",
      })
    );
    return true;
  } catch (err) {
    if (err instanceof ConditionalCheckFailedException) {
      return false;
    }
    throw err;
  }
}

export async function releaseEvent(eventId: string): Promise<void> {
  const config = loadConfig();
  const client = getDocClient();

  await client.send(
    new DeleteCommand({
      TableName: config.idempotencyTableName,
      Key: { event_id: eventId },
    })
  );
}

export function resetIdempotencyClient(): void {
  docClient = null;
}
