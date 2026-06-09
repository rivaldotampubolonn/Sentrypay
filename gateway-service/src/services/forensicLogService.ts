import crypto from "crypto";
import { Schema, model } from "mongoose";
import { TransactionEvent } from "../types/transaction";

interface ForensicLog {
  transactionId: string;
  ipAddress: string;
  userAgent: string;
  deviceId: string;
  transactionHash: string;
  fraudProbability: number;
  createdAt: Date;
}

const forensicLogSchema = new Schema<ForensicLog>(
  {
    transactionId: { type: String, required: true },
    ipAddress: { type: String, required: true },
    userAgent: { type: String, required: true },
    deviceId: { type: String, required: true },
    transactionHash: { type: String, required: true, index: true },
    fraudProbability: { type: Number, required: true },
    createdAt: { type: Date, default: Date.now }
  },
  { collection: "forensic_logs" }
);

const ForensicLogModel = model<ForensicLog>("ForensicLog", forensicLogSchema);

export const hashTransaction = (event: TransactionEvent): string => {
  const digestInput = `${event.transactionId}:${event.cardId}:${event.amount}:${event.timestamp}`;
  return crypto.createHash("sha256").update(digestInput).digest("hex");
};

export const writeForensicLog = async (event: TransactionEvent, fraudProbability: number): Promise<void> => {
  await ForensicLogModel.create({
    transactionId: event.transactionId,
    ipAddress: event.ipAddress,
    userAgent: event.userAgent,
    deviceId: event.deviceId,
    transactionHash: hashTransaction(event),
    fraudProbability
  });
};
