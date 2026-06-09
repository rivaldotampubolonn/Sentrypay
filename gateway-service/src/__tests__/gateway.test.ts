/**
 * SentryPay Gateway — Integration Tests (supertest)
 *
 * Tests the HTTP layer (routes, middleware, validation) without requiring
 * live database connections. DB and intelligence calls are mocked.
 */

import request from "supertest";

// ---------------------------------------------------------------------------
// Mock environment variables BEFORE importing app modules.
// ---------------------------------------------------------------------------
process.env.PORT = "4000";
process.env.NODE_ENV = "test";
process.env.POSTGRES_HOST = "localhost";
process.env.POSTGRES_PORT = "5432";
process.env.POSTGRES_DB = "sentrypay";
process.env.POSTGRES_USER = "sentrypay";
process.env.POSTGRES_PASSWORD = "test_password_only";
process.env.MONGO_URI = "mongodb://localhost:27017/sentrypay_test";
process.env.MQTT_BROKER_URL = "mqtt://localhost:1883";
process.env.MQTT_TOPIC = "sentrypay/transactions";
process.env.INTELLIGENCE_API_URL = "http://localhost:8000";
process.env.JWT_SECRET = "test-jwt-secret-at-least-12-chars";
process.env.JWT_EXPIRES_IN = "1h";
process.env.FRONTEND_ORIGIN = "http://localhost:5173";
process.env.DEMO_USERNAME = "analyst";
// bcrypt hash of "SentryPay2026!" with cost 10
process.env.DEMO_PASSWORD_HASH =
  "$2a$10$LS8bTRTJIeohhY1.Zf.GUu3cCxC0GULnlE8q9BC7oY/Z24vHjFKIa";

// ---------------------------------------------------------------------------
// Mock external dependencies (datastores, intelligence, MQTT, socket.io)
// ---------------------------------------------------------------------------
jest.mock("../config/datastores", () => ({
  postgresPool: { query: jest.fn().mockResolvedValue({ rows: [] }) },
  connectMongo: jest.fn().mockResolvedValue(undefined),
  initPostgres: jest.fn().mockResolvedValue(undefined),
}));

jest.mock("../services/intelligenceClient", () => ({
  inferFraudRisk: jest.fn().mockResolvedValue({
    fraudProbability: 0.12,
    isFraud: false,
    riskReasons: ["normal_behavior"],
  }),
  verifyFace: jest.fn().mockResolvedValue({
    verified: true,
    similarityScore: 0.95,
    threshold: 0.6,
  }),
}));

jest.mock("../services/socketHub", () => ({
  initializeSocketHub: jest.fn(),
  getSocketHub: jest.fn().mockReturnValue({ emit: jest.fn() }),
}));

jest.mock("../services/mqttListener", () => ({
  startMqttListener: jest.fn(),
}));

jest.mock("mongoose", () => {
  const mModel = jest.fn().mockReturnValue({
    create: jest.fn().mockResolvedValue({}),
  });
  return {
    connect: jest.fn().mockResolvedValue(undefined),
    Schema: jest.fn().mockReturnValue({}),
    model: mModel,
    __esModule: true,
    default: { connect: jest.fn() },
  };
});

// ---------------------------------------------------------------------------
// Import app AFTER mocks are set up
// ---------------------------------------------------------------------------
import { app } from "../app";

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------
describe("Gateway Service", () => {
  describe("GET /health", () => {
    it("should return 200 with status ok", async () => {
      const res = await request(app).get("/health");
      expect(res.status).toBe(200);
      expect(res.body).toMatchObject({ status: "ok", service: "gateway-service" });
    });

    it("should include X-Request-Id header", async () => {
      const res = await request(app).get("/health");
      expect(res.headers["x-request-id"]).toBeDefined();
    });

    it("should echo X-Request-Id if provided", async () => {
      const customId = "test-request-id-12345";
      const res = await request(app).get("/health").set("X-Request-Id", customId);
      expect(res.headers["x-request-id"]).toBe(customId);
    });
  });

  describe("POST /api/auth/login", () => {
    it("should reject invalid payload (missing fields)", async () => {
      const res = await request(app).post("/api/auth/login").send({});
      expect(res.status).toBe(400);
    });

    it("should reject wrong username", async () => {
      const res = await request(app)
        .post("/api/auth/login")
        .send({ username: "wronguser", password: "SentryPay2026!" });
      expect(res.status).toBe(401);
    });

    it("should reject wrong password", async () => {
      const res = await request(app)
        .post("/api/auth/login")
        .send({ username: "analyst", password: "wrongpassword" });
      expect(res.status).toBe(401);
    });

    it("should return accessToken for valid credentials", async () => {
      const res = await request(app)
        .post("/api/auth/login")
        .send({ username: "analyst", password: "SentryPay2026!" });
      expect(res.status).toBe(200);
      expect(res.body.accessToken).toBeDefined();
      expect(res.body.tokenType).toBe("Bearer");
    });
  });

  describe("POST /api/transactions/submit", () => {
    it("should reject requests without auth token", async () => {
      const res = await request(app).post("/api/transactions/submit").send({});
      expect(res.status).toBe(401);
    });

    it("should reject invalid transaction payload", async () => {
      // First get a valid token
      const loginRes = await request(app)
        .post("/api/auth/login")
        .send({ username: "analyst", password: "SentryPay2026!" });
      const token = loginRes.body.accessToken;

      const res = await request(app)
        .post("/api/transactions/submit")
        .set("Authorization", `Bearer ${token}`)
        .send({ invalid: "data" });
      expect(res.status).toBe(400);
    });

    it("should accept valid transaction with auth", async () => {
      const loginRes = await request(app)
        .post("/api/auth/login")
        .send({ username: "analyst", password: "SentryPay2026!" });
      const token = loginRes.body.accessToken;

      const res = await request(app)
        .post("/api/transactions/submit")
        .set("Authorization", `Bearer ${token}`)
        .send({
          transaction_id: "550e8400-e29b-41d4-a716-446655440000",
          amount: 150.0,
          merchant: "Test Shop",
          mcc: 5411,
          latitude: -6.2,
          longitude: 106.8,
          device_id: "test-device",
          card_id: "test-card",
          timestamp: new Date().toISOString(),
        });
      expect(res.status).toBe(202);
      expect(res.body.message).toContain("accepted");
    });
  });
});
