// Rate Limiter Middleware for request throttling

import { Request, Response, NextFunction } from "express";

// In-memory sliding window store per IP
interface RequestRecord {
  timestamps: number[];
}

const ipStore: Map<string, RequestRecord> = new Map();

// Clean up stale entries every 5 minutes
setInterval(() => {
  const cutoff = Date.now() - 10 * 60 * 1000;
  for (const [ip, record] of ipStore.entries()) {
    record.timestamps = record.timestamps.filter((ts) => ts > cutoff);
    if (record.timestamps.length === 0) {
      ipStore.delete(ip);
    }
  }
}, 5 * 60 * 1000);

// Rate Limiter Factory
interface RateLimitConfig {
  /** Maximum requests allowed within the window */
  maxRequests: number;
  /** Time window in milliseconds */
  windowMs: number;
  /** Human-readable label for logging */
  label: string;
}

  // Creates a sliding-window rate limiter middleware
export const createRateLimiter = (config: RateLimitConfig) => {
  return (req: Request, res: Response, next: NextFunction): void => {
    const clientIp =
      (req.headers["x-forwarded-for"] as string)?.split(",")[0]?.trim() ||
      req.socket.remoteAddress ||
      "unknown";

    const storeKey = `${config.label}:${clientIp}`;
    const now = Date.now();
    const windowStart = now - config.windowMs;

    // Get or create record
    let record = ipStore.get(storeKey);
    if (!record) {
      record = { timestamps: [] };
      ipStore.set(storeKey, record);
    }

    // Purge timestamps outside the window
    record.timestamps = record.timestamps.filter((ts) => ts > windowStart);

    // Check limit
    if (record.timestamps.length >= config.maxRequests) {
      const retryAfterMs =
        record.timestamps[0] + config.windowMs - now;
      const retryAfterSec = Math.ceil(retryAfterMs / 1000);

      // Standard rate limit headers (IETF draft-ietf-httpapi-ratelimit-headers)
      res.set({
        "RateLimit-Limit": String(config.maxRequests),
        "RateLimit-Remaining": "0",
        "RateLimit-Reset": String(retryAfterSec),
        "Retry-After": String(retryAfterSec),
      });

      res.status(429).json({
        message: "Too many requests. Please try again later.",
        retryAfterSeconds: retryAfterSec,
      });
      return;
    }

    // Record this request
    record.timestamps.push(now);

    // Attach rate limit headers for successful requests
    res.set({
      "RateLimit-Limit": String(config.maxRequests),
      "RateLimit-Remaining": String(
        config.maxRequests - record.timestamps.length
      ),
    });

    next();
  };
};

// Pre-configured limiters for different endpoint types

// General API rate limiter (100 req/min)
export const generalRateLimiter = createRateLimiter({
  maxRequests: 100,
  windowMs: 60 * 1000,
  label: "general",
});

// Auth rate limiter (10 req/min)
export const authRateLimiter = createRateLimiter({
  maxRequests: 10,
  windowMs: 60 * 1000,
  label: "auth",
});

// Transaction rate limiter (30 req/min)
export const transactionRateLimiter = createRateLimiter({
  maxRequests: 30,
  windowMs: 60 * 1000,
  label: "transaction",
});
