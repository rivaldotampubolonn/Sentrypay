export interface TransactionEvent {
  transactionId: string;
  userId: string;
  deviceId: string;
  cardId: string;
  amount: number;
  merchant: string;
  mcc?: number;
  currency: string;
  ipAddress: string;
  userAgent: string;
  latitude?: number;
  longitude?: number;
  timestamp: string;
}

export interface IntelligenceResult {
  fraudProbability: number;
  isFraud: boolean;
  riskReasons: string[];
}

export interface FaceVerificationResult {
  verified: boolean;
  similarityScore: number;
  threshold: number;
}
