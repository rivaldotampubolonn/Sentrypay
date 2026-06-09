import mqtt from "mqtt";
import { z } from "zod";
import { env } from "../config/env";
import { logger } from "../config/logger";
import { processTransaction } from "./transactionProcessor";

const transactionEventSchema = z.object({
  transactionId: z.string().uuid(),
  userId: z.string().min(1),
  deviceId: z.string().min(1),
  cardId: z.string().min(1),
  amount: z.number().nonnegative(),
  merchant: z.string().min(1),
  mcc: z.number().optional(),
  currency: z.string().length(3),
  ipAddress: z.string().min(7),
  userAgent: z.string().min(1),
  latitude: z.number().optional(),
  longitude: z.number().optional(),
  timestamp: z.string().datetime()
});

export const startMqttListener = (): void => {
  const client = mqtt.connect(env.MQTT_BROKER_URL);

  client.on("connect", () => {
    logger.info("mqtt_connected", { broker: env.MQTT_BROKER_URL, topic: env.MQTT_TOPIC });
    client.subscribe(env.MQTT_TOPIC, (err) => {
      if (err) {
        logger.error("mqtt_subscribe_failed", { topic: env.MQTT_TOPIC, error: String(err) });
      }
    });
  });

  client.on("message", async (_topic, payload) => {
    try {
      const parsedPayload = JSON.parse(payload.toString()) as unknown;
      const event = transactionEventSchema.parse(parsedPayload);
      await processTransaction(event);
    } catch (error) {
      logger.error("mqtt_message_invalid", { error: String(error) });
    }
  });

  client.on("error", (error) => {
    logger.error("mqtt_client_error", { error: String(error) });
  });
};
