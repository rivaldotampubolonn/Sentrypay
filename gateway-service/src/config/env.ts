import fs from "fs";
import dotenv from "dotenv";
import { z } from "zod";

dotenv.config();

// Helper to read file-backed secrets (*_FILE)
function readSecret(envKey: string): string | undefined {
  const direct = process.env[envKey];
  if (direct) return direct;

  const filePath = process.env[`${envKey}_FILE`];
  if (filePath) {
    try {
      return fs.readFileSync(filePath, "utf-8").trim();
    } catch (err) {
      console.error(`Failed to read secret file for ${envKey}_FILE at ${filePath}`, err);
    }
  }
  return undefined;
}

// Inject file-based secrets into process.env before Zod parsing
for (const key of ["JWT_SECRET", "DEMO_PASSWORD_HASH", "POSTGRES_PASSWORD"]) {
  if (!process.env[key]) {
    const fromFile = readSecret(key);
    if (fromFile) {
      process.env[key] = fromFile;
    }
  }
}

const envSchema = z.object({
  PORT: z.coerce.number().default(4000),
  NODE_ENV: z.string().default("development"),
  POSTGRES_HOST: z.string(),
  POSTGRES_PORT: z.coerce.number().default(5432),
  POSTGRES_DB: z.string(),
  POSTGRES_USER: z.string(),
  POSTGRES_PASSWORD: z.string(),
  MONGO_URI: z.string().url(),
  MQTT_BROKER_URL: z.string(),
  MQTT_TOPIC: z.string(),
  INTELLIGENCE_API_URL: z.string().url(),
  JWT_SECRET: z.string().min(12),
  JWT_EXPIRES_IN: z.string().default("8h"),
  FRONTEND_ORIGIN: z.string().default("http://localhost:5173"),
  DEMO_USERNAME: z.string().default("analyst"),
  DEMO_PASSWORD_HASH: z.string()
});

const parsed = envSchema.safeParse(process.env);

if (!parsed.success) {
  console.error("Invalid environment configuration", parsed.error.flatten().fieldErrors);
  process.exit(1);
}

export const env = parsed.data;
