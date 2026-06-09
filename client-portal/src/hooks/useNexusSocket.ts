import { useEffect, useState } from "react";
import { io, Socket } from "socket.io-client";

export interface FraudAlert {
  transactionId: string;
  userId: string;
  amount: number;
  merchant: string;
  fraudProbability: number;
  riskReasons: string[];
  timestamp: string;
}

export interface FaceEvent {
  verified: boolean;
  similarityScore: number;
  timestamp: string;
}

const socketUrl = import.meta.env.VITE_SOCKET_URL || "http://localhost:4000";

export const useNexusSocket = (): {
  connected: boolean;
  alerts: FraudAlert[];
  accepted: string[];
  faceEvents: FaceEvent[];
} => {
  const [connected, setConnected] = useState(false);
  const [alerts, setAlerts] = useState<FraudAlert[]>([]);
  const [accepted, setAccepted] = useState<string[]>([]);
  const [faceEvents, setFaceEvents] = useState<FaceEvent[]>([]);

  useEffect(() => {
    const socket: Socket = io(socketUrl, { 
      transports: ["polling"],
      reconnection: true,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
      reconnectionAttempts: 5
    });

    socket.on("connect", () => {
      console.log("Socket connected", socket.id);
      setConnected(true);
    });
    socket.on("disconnect", (reason) => {
      console.log("Socket disconnected", reason);
      setConnected(false);
    });
    socket.on("connect_error", (error) => {
      console.log("Socket connect_error", error?.message || error);
    });
    socket.onAny((event, ...args) => {
      console.log("Socket event", event, args);
    });

    socket.on("fraud_alert", (event: FraudAlert) => {
      setAlerts((prev) => [event, ...prev].slice(0, 20));
    });

    socket.on("transaction_accepted", (event: { transactionId: string }) => {
      setAccepted((prev) => [event.transactionId, ...prev].slice(0, 20));
    });

    socket.on("face_verified", (event: FaceEvent) => {
      setFaceEvents((prev) => [event, ...prev].slice(0, 20));
    });

    return () => {
      socket.disconnect();
    };
  }, []);

  return { connected, alerts, accepted, faceEvents };
};
