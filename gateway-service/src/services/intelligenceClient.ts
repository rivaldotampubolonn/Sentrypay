import axios, { InternalAxiosRequestConfig } from "axios";
import { env } from "../config/env";
import { FaceVerificationResult, IntelligenceResult, TransactionEvent } from "../types/transaction";

const intelligenceApi = axios.create({
  baseURL: env.INTELLIGENCE_API_URL,
  timeout: 5000
});

/**
 * Forward the X-Request-Id header from the current async context.
 * In a real implementation this would read from AsyncLocalStorage;
 * here we inject it manually via the optional `requestId` parameter.
 */
export const inferFraudRisk = async (event: TransactionEvent, requestId?: string): Promise<IntelligenceResult> => {
  const headers: Record<string, string> = {};
  if (requestId) {
    headers["X-Request-Id"] = requestId;
  }

  const response = await intelligenceApi.post<IntelligenceResult>("/v1/inference/fraud", {
    transaction_id: event.transactionId,
    amount: event.amount,
    merchant: event.merchant,
    mcc: event.mcc,
    latitude: event.latitude,
    longitude: event.longitude,
    device_id: event.deviceId,
    card_id: event.cardId,
    timestamp: event.timestamp
  }, { headers });

  return response.data;
};

export const verifyFace = async (
  probeImageBase64: string,
  referenceImageBase64: string,
  requestId?: string
): Promise<FaceVerificationResult> => {
  const headers: Record<string, string> = {};
  if (requestId) {
    headers["X-Request-Id"] = requestId;
  }

  const response = await intelligenceApi.post<FaceVerificationResult>("/v1/vision/verify-face", {
    probe_image_base64: probeImageBase64,
    reference_image_base64: referenceImageBase64
  }, { headers });

  return response.data;
};
