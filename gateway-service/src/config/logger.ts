/**
 * SentryPay-Nexus — Structured JSON Logger
 *
 * Provides request-id correlated, structured logging for the gateway service.
 * All log entries are emitted as single-line JSON to stdout for easy
 * consumption by log aggregators (ELK, Datadog, CloudWatch, etc.).
 */

import { Request } from "express";

interface LogEntry {
  timestamp: string;
  level: string;
  request_id?: string;
  message: string;
  [key: string]: unknown;
}

function emit(level: string, message: string, extra?: Record<string, unknown>): void {
  const entry: LogEntry = {
    timestamp: new Date().toISOString(),
    level,
    message,
    ...extra,
  };
  const line = JSON.stringify(entry);
  if (level === "error") {
    process.stderr.write(line + "\n");
  } else {
    process.stdout.write(line + "\n");
  }
}

export const logger = {
  info: (message: string, extra?: Record<string, unknown>) => emit("info", message, extra),
  warn: (message: string, extra?: Record<string, unknown>) => emit("warn", message, extra),
  error: (message: string, extra?: Record<string, unknown>) => emit("error", message, extra),
  debug: (message: string, extra?: Record<string, unknown>) => emit("debug", message, extra),
};

/**
 * Create a per-request logger that automatically includes the request_id.
 */
export function createRequestLogger(req: Request) {
  const requestId = req.id;
  const wrap = (level: string) => (message: string, extra?: Record<string, unknown>) => {
    emit(level, message, { request_id: requestId, ...extra });
  };
  return {
    info: wrap("info"),
    warn: wrap("warn"),
    error: wrap("error"),
    debug: wrap("debug"),
  };
}
