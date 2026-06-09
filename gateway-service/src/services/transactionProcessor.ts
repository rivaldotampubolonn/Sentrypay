import { postgresPool } from "../config/datastores";
import { logger } from "../config/logger";
import { IntelligenceResult, TransactionEvent } from "../types/transaction";
import { inferFraudRisk } from "./intelligenceClient";
import { writeForensicLog } from "./forensicLogService";
import { getSocketHub } from "./socketHub";

const insertTransaction = async (event: TransactionEvent, intelligence: IntelligenceResult): Promise<void> => {
  await postgresPool.query(
    `
      INSERT INTO transactions (
        id,
        device_id,
        amount,
        merchant,
        mcc,
        transaction_ts,
        fraud_probability,
        is_fraud,
        raw_payload
      )
      VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
    `,
    [
      event.transactionId,
      event.deviceId,
      event.amount,
      event.merchant,
      event.mcc ?? null,
      event.timestamp,
      intelligence.fraudProbability,
      intelligence.isFraud,
      JSON.stringify(event)
    ]
  );
};

export const processTransaction = async (event: TransactionEvent, requestId?: string): Promise<void> => {
  const intelligence = await inferFraudRisk(event, requestId);

  logger.info("fraud_inference_result", {
    request_id: requestId,
    transaction_id: event.transactionId,
    fraud_probability: intelligence.fraudProbability,
    is_fraud: intelligence.isFraud,
    risk_reasons: intelligence.riskReasons
  });

  await insertTransaction(event, intelligence);

  if (intelligence.isFraud) {
    logger.warn("fraud_alert_emitted", {
      request_id: requestId,
      transaction_id: event.transactionId,
      amount: event.amount,
      merchant: event.merchant,
      fraud_probability: intelligence.fraudProbability
    });
    await writeForensicLog(event, intelligence.fraudProbability);
    getSocketHub().emit("fraud_alert", {
      transactionId: event.transactionId,
      userId: event.userId,
      amount: event.amount,
      merchant: event.merchant,
      fraudProbability: intelligence.fraudProbability,
      riskReasons: intelligence.riskReasons,
      timestamp: event.timestamp
    });
  } else {
    logger.info("transaction_accepted_emitted", {
      request_id: requestId,
      transaction_id: event.transactionId,
      amount: event.amount,
      merchant: event.merchant
    });
    getSocketHub().emit("transaction_accepted", {
      transactionId: event.transactionId,
      amount: event.amount,
      merchant: event.merchant,
      timestamp: event.timestamp
    });
  }
};
