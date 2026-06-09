import { Router } from "express";
import { z } from "zod";
import { authenticateJwt } from "../middleware/authenticate";
import { logger } from "../config/logger";
import { transactionRateLimiter } from "../middleware/rateLimiter";
import { processTransaction } from "../services/transactionProcessor";
import { verifyFace } from "../services/intelligenceClient";
import { getSocketHub } from "../services/socketHub";

const manualTransactionSchema = z.object({
  transactionId: z.string().uuid(),
  userId: z.string().min(1),
  deviceId: z.string().min(1),
  cardId: z.string().min(1),
  amount: z.number().positive(),
  merchant: z.string().min(1),
  mcc: z.number().optional(),
  currency: z.string().length(3),
  ipAddress: z.string().min(7),
  userAgent: z.string().min(3),
  latitude: z.number().optional(),
  longitude: z.number().optional(),
  timestamp: z.string().datetime()
});

const faceVerifySchema = z.object({
  probeImageBase64: z.string().min(100),
  referenceImageBase64: z.string().min(100)
});

const quickTransactionSchema = z.object({
  transaction_id: z.string().uuid(),
  amount: z.number().positive(),
  merchant: z.string(),
  mcc: z.number().optional(),
  latitude: z.number().optional(),
  longitude: z.number().optional(),
  device_id: z.string(),
  card_id: z.string(),
  timestamp: z.string().datetime().optional()
});

export const transactionRouter = Router();

transactionRouter.use(authenticateJwt);
transactionRouter.use(transactionRateLimiter);

transactionRouter.post("/manual", async (req, res) => {
  const parsed = manualTransactionSchema.safeParse(req.body);

  if (!parsed.success) {
    res.status(400).json({ message: "Invalid transaction payload", details: parsed.error.flatten() });
    return;
  }

  await processTransaction(parsed.data, req.id);
  res.status(202).json({ message: "Transaction accepted for processing" });
});

transactionRouter.post("/submit", async (req, res) => {
  const parsed = quickTransactionSchema.safeParse(req.body);

  if (!parsed.success) {
    res.status(400).json({ message: "Invalid transaction payload", details: parsed.error.flatten() });
    return;
  }

  const data = {
    transactionId: parsed.data.transaction_id,
    userId: "analyst",
    deviceId: parsed.data.device_id,
    cardId: parsed.data.card_id,
    amount: parsed.data.amount,
    merchant: parsed.data.merchant,
    mcc: parsed.data.mcc || 5411,
    currency: "IDR",
    ipAddress: "127.0.0.1",
    userAgent: "SentryPay-Nexus/1.0",
    latitude: parsed.data.latitude || -6.2,
    longitude: parsed.data.longitude || 106.8,
    timestamp: parsed.data.timestamp || new Date().toISOString()
  };

  try {
    await processTransaction(data, req.id);
    res.status(202).json({ message: "Transaction accepted for processing" });
  } catch (err) {
    logger.error("transaction_submit_failed", { request_id: req.id, error: String(err) });
    res.status(500).json({ message: "Failed to process transaction", error: String(err) });
  }
});

transactionRouter.post("/verify-face", async (req, res) => {
  const parsed = faceVerifySchema.safeParse(req.body);

  if (!parsed.success) {
    res.status(400).json({ message: "Invalid face verification payload" });
    return;
  }

  const result = await verifyFace(parsed.data.probeImageBase64, parsed.data.referenceImageBase64, req.id);
  getSocketHub().emit("face_verified", {
    verified: result.verified,
    similarityScore: result.similarityScore,
    timestamp: new Date().toISOString()
  });
  res.json(result);
});
