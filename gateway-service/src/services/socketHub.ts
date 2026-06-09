import { Server as HttpServer } from "http";
import { Server } from "socket.io";
import { env } from "../config/env";
import { logger } from "../config/logger";

let io: Server | null = null;

export const initializeSocketHub = (server: HttpServer): Server => {
  io = new Server(server, {
    transports: ["websocket", "polling"],
    cors: {
      origin: env.FRONTEND_ORIGIN,
      methods: ["GET", "POST"],
      credentials: true
    }
  });

  io.on("connection", (socket) => {
    logger.info("socket_connected", { socket_id: socket.id, address: socket.handshake.address });
    socket.emit("nexus_status", {
      status: "connected",
      timestamp: new Date().toISOString()
    });

    socket.on("disconnect", (reason) => {
      logger.info("socket_disconnected", { socket_id: socket.id, reason });
    });
  });

  return io;
};

export const getSocketHub = (): Server => {
  if (!io) {
    throw new Error("Socket hub not initialized");
  }

  return io;
};
