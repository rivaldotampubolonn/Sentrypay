import cors from "cors";
import crypto from "crypto";
import express, { Request, Response, NextFunction } from "express";
import helmet from "helmet";
import { env } from "./config/env";
import { logger } from "./config/logger";
import { authRateLimiter, generalRateLimiter } from "./middleware/rateLimiter";
import { authRouter } from "./routes/authRoutes";
import { transactionRouter } from "./routes/transactionRoutes";

export const app = express();

// Security headers
app.use(helmet());
app.use(cors({ origin: env.FRONTEND_ORIGIN }));
app.use(express.json({ limit: "1mb" }));

// Request-ID middleware for correlation tracing
app.use((req: Request, res: Response, next: NextFunction) => {
  const incomingId = req.header("X-Request-Id");
  const requestId = incomingId || crypto.randomUUID();
  req.id = requestId;
  res.setHeader("X-Request-Id", requestId);
  next();
});

// Access logging
app.use((req: Request, res: Response, next: NextFunction) => {
  const start = Date.now();
  res.on("finish", () => {
    logger.info("http_request", {
      request_id: req.id,
      method: req.method,
      path: req.originalUrl,
      status: res.statusCode,
      duration_ms: Date.now() - start,
      ip: req.ip,
      user_agent: req.get("User-Agent"),
    });
  });
  next();
});

app.use(generalRateLimiter);

app.get("/health", (_req, res) => {
  res.json({ status: "ok", service: "gateway-service", environment: env.NODE_ENV });
});

app.use("/api/auth", authRateLimiter, authRouter);
app.use("/api/transactions", transactionRouter);
