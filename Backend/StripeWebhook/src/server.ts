import { Buffer } from "node:buffer";
import {
  createServer,
  type IncomingMessage,
  type ServerResponse,
} from "node:http";
import { handleWebhook } from "./handler.js";
import { closeSql } from "./db.js";
import { logger } from "./logger.js";

const STRIPE_SIGNATURE_HEADER = "stripe-signature";
const WEBHOOK_PATH = "/";
const MAX_BODY_BYTES = 1_048_576;
const DEFAULT_PORT = 8080;

function parsePort(): number {
  const raw = process.env.PORT;
  if (typeof raw !== "string" || raw.trim().length === 0) {
    return DEFAULT_PORT;
  }
  const parsed = Number.parseInt(raw.trim(), 10);
  if (!Number.isFinite(parsed) || parsed <= 0 || parsed > 65535) {
    throw new Error(`Invalid PORT value: ${raw}`);
  }
  return parsed;
}

function getHeader(req: IncomingMessage, name: string): string | null {
  const value = req.headers[name];
  if (typeof value === "string") {
    return value;
  }
  if (Array.isArray(value) && value.length > 0) {
    return value[0] ?? null;
  }
  return null;
}

function readRawBody(req: IncomingMessage): Promise<Buffer> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    let total = 0;
    let settled = false;

    const fail = (err: Error): void => {
      if (settled) {
        return;
      }
      settled = true;
      req.destroy();
      reject(err);
    };

    req.on("data", (chunk: Buffer) => {
      total += chunk.length;
      if (total > MAX_BODY_BYTES) {
        fail(new Error("Request body exceeds maximum allowed size"));
        return;
      }
      chunks.push(chunk);
    });

    req.on("end", () => {
      if (settled) {
        return;
      }
      settled = true;
      resolve(Buffer.concat(chunks));
    });

    req.on("error", (err) => {
      fail(err instanceof Error ? err : new Error(String(err)));
    });
  });
}

function sendJson(
  res: ServerResponse,
  statusCode: number,
  body: Record<string, unknown>
): void {
  const serialized = JSON.stringify(body);
  res.writeHead(statusCode, {
    "content-type": "application/json",
    "content-length": Buffer.byteLength(serialized),
  });
  res.end(serialized);
}

async function route(
  req: IncomingMessage,
  res: ServerResponse
): Promise<void> {
  const method = req.method ?? "GET";
  const url = req.url ?? "/";
  const path = url.split("?")[0] ?? "/";

  if (method === "GET" && (path === "/healthz" || path === "/health")) {
    sendJson(res, 200, { status: "ok" });
    return;
  }

  if (method !== "POST" || path !== WEBHOOK_PATH) {
    sendJson(res, 404, { error: "Not found" });
    return;
  }

  let rawBody: Buffer;
  try {
    rawBody = await readRawBody(req);
  } catch (err) {
    logger.warn("request_body_read_failed", { error: err as Error });
    sendJson(res, 400, { error: "Invalid request body" });
    return;
  }

  const signature = getHeader(req, STRIPE_SIGNATURE_HEADER);
  const result = await handleWebhook(rawBody, signature);
  sendJson(res, result.statusCode, result.body);
}

const server = createServer((req, res) => {
  route(req, res).catch((err) => {
    logger.error("unhandled_request_error", { error: err as Error });
    if (!res.headersSent) {
      sendJson(res, 500, { error: "Internal server error" });
    } else {
      res.end();
    }
  });
});

const port = parsePort();
server.listen(port, () => {
  logger.info("server_listening", { port });
});

function shutdown(signal: string): void {
  logger.info("server_shutdown_initiated", { signal });
  server.close(() => {
    closeSql()
      .catch((err) => {
        logger.error("sql_close_failed", { error: err as Error });
      })
      .finally(() => {
        process.exit(0);
      });
  });
}

process.on("SIGTERM", () => shutdown("SIGTERM"));
process.on("SIGINT", () => shutdown("SIGINT"));
