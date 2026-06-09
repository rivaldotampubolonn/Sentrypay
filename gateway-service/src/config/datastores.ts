import mongoose from "mongoose";
import { Pool } from "pg";
import { env } from "./env";

export const postgresPool = new Pool({
  host: env.POSTGRES_HOST,
  port: env.POSTGRES_PORT,
  database: env.POSTGRES_DB,
  user: env.POSTGRES_USER,
  password: env.POSTGRES_PASSWORD
});

export const connectMongo = async (): Promise<void> => {
  await mongoose.connect(env.MONGO_URI);
};

export const initPostgres = async (): Promise<void> => {
  await postgresPool.query(`
    CREATE TABLE IF NOT EXISTS transactions (
      id UUID PRIMARY KEY,
      device_id TEXT NOT NULL,
      amount NUMERIC(12,2) NOT NULL,
      merchant TEXT NOT NULL,
      mcc INTEGER,
      transaction_ts TIMESTAMPTZ NOT NULL,
      fraud_probability NUMERIC(6,5) NOT NULL,
      is_fraud BOOLEAN NOT NULL,
      raw_payload JSONB NOT NULL
    );
  `);
};
