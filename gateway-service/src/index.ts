import http from "http";
import { app } from "./app";
import { connectMongo, initPostgres } from "./config/datastores";
import { env } from "./config/env";
import { logger } from "./config/logger";
import { startMqttListener } from "./services/mqttListener";
import { initializeSocketHub } from "./services/socketHub";

const bootstrap = async (): Promise<void> => {
  await connectMongo();
  await initPostgres();

  const server = http.createServer(app);
  initializeSocketHub(server);
  startMqttListener();

  server.listen(env.PORT, () => {
    logger.info("gateway_started", { port: env.PORT, environment: env.NODE_ENV });
  });
};

bootstrap().catch((error) => {
  logger.error("gateway_bootstrap_failed", { error: String(error) });
  process.exit(1);
});
