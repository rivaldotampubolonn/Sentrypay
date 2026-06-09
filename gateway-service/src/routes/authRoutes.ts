import { Router } from "express";
import bcrypt from "bcryptjs";
import jwt from "jsonwebtoken";
import { z } from "zod";
import { env } from "../config/env";

const credentialsSchema = z.object({
  username: z.string().min(3),
  password: z.string().min(8)
});

export const authRouter = Router();

authRouter.post("/login", async (req, res) => {
  const parsed = credentialsSchema.safeParse(req.body);

  if (!parsed.success) {
    res.status(400).json({ message: "Invalid credentials payload" });
    return;
  }

  const { username, password } = parsed.data;

  if (username !== env.DEMO_USERNAME) {
    res.status(401).json({ message: "Authentication failed" });
    return;
  }

  const passwordMatches = await bcrypt.compare(password, env.DEMO_PASSWORD_HASH);

  if (!passwordMatches) {
    res.status(401).json({ message: "Authentication failed" });
    return;
  }

  const token = jwt.sign({ role: "analyst" }, env.JWT_SECRET as string, {
    expiresIn: (env.JWT_EXPIRES_IN || "24h") as jwt.SignOptions["expiresIn"],
    subject: username
  });

  res.json({
    accessToken: token,
    tokenType: "Bearer",
    expiresIn: env.JWT_EXPIRES_IN
  });
});
