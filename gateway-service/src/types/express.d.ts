import { JwtPayload } from "jsonwebtoken";

declare global {
  namespace Express {
    interface Request {
      auth?: JwtPayload & { sub: string; role: string };
      /** Unique request identifier for log correlation. */
      id?: string;
    }
  }
}

export {};
