# SentryPay-Nexus — Information Security Policy

*ISO 27001:2022 Aligned | Version 2.0 | May 2026*

---

## 1. Purpose

This document establishes the information security policy for the SentryPay-Nexus Ecosystem — a distributed real-time fraud detection system. It defines the security controls, procedures, and responsibilities required to protect transaction data, forensic evidence, and system integrity.

## 2. Scope

This policy applies to all components of the SentryPay-Nexus platform:

* **Gateway Service**
  * **Type**: Node.js API & Orchestration
  * **Data Classification**: **Confidential** — handles authentication, transaction routing
* **Intelligence Service**
  * **Type**: Python ML Inference
  * **Data Classification**: **Internal** — processes anonymized feature vectors
* **Client Portal**
  * **Type**: React Dashboard
  * **Data Classification**: **Public** — displays aggregated alerts (no PII)
* **PostgreSQL**
  * **Type**: Transaction Storage
  * **Data Classification**: **Confidential** — transaction records with card IDs
* **MongoDB**
  * **Type**: Forensic Evidence Store
  * **Data Classification**: **Restricted** — IP addresses, device fingerprints
* **MQTT Broker**
  * **Type**: Message Transport
  * **Data Classification**: **Confidential** — real-time transaction payloads

## 3. Information Security Objectives (ISO 27001 §6.2)

1. **Confidentiality** — Ensure only authorized users access sensitive data
2. **Integrity** — Prevent unauthorized modification of transaction and forensic records
3. **Availability** — Maintain 99.5% uptime for real-time fraud detection

## 4. Access Control (Annex A.9)

### 4.1 Authentication
- All API access requires **JWT Bearer tokens** (HMAC-SHA256 signed)
- Tokens expire after **8 hours** (configurable via `JWT_EXPIRES_IN`)
- Passwords stored using **bcrypt** (cost factor 10, adaptive hashing)

### 4.2 Authorization
- Role-based access: `analyst` role required for transaction endpoints
- Public endpoints limited to: `/health` (health check only)
- Authentication middleware applied at route level (`authenticateJwt`)

### 4.3 Rate Limiting
* **Authentication**
  * **Limit**: 10 requests/min per IP
  * **Purpose**: Anti brute-force
* **Transaction Submission**
  * **Limit**: 30 requests/min per IP
  * **Purpose**: Anti-flooding
* **General API**
  * **Limit**: 100 requests/min per IP
  * **Purpose**: DDoS mitigation

## 5. Cryptographic Controls (Annex A.10)

* **Password Storage**
  * **Algorithm**: bcrypt (cost 10)
  * **Implementation**: `bcryptjs` in `authRoutes.ts`
* **Evidence Integrity**
  * **Algorithm**: SHA-256
  * **Implementation**: `crypto.createHash('sha256')` in `forensicLogService.ts`
* **Token Signing**
  * **Algorithm**: HMAC-SHA256
  * **Implementation**: `jsonwebtoken` in `authRoutes.ts`
* **Data Transport**
  * **Algorithm**: MQTT (TLS optional)
  * **Implementation**: `mqtt://` (dev), `mqtts://` (prod)

### 5.1 Key Management
- JWT secret stored as environment variable (`JWT_SECRET`)
- Minimum 12 characters enforced via Zod schema validation
- **Docker Secrets support:** All sensitive env vars (`JWT_SECRET`, `DEMO_PASSWORD_HASH`, `POSTGRES_PASSWORD`) support `*_FILE` variants — the gateway reads secrets from mounted files (e.g. `/run/secrets/jwt_secret`) when `JWT_SECRET_FILE` is set, enabling Docker Swarm and Kubernetes native secret management
- `.env.example` files contain **placeholder values only** — no real secrets are committed to version control
- **Production requirement:** Rotate keys every 90 days, use secrets manager (AWS Secrets Manager / HashiCorp Vault)

## 6. Network Security (Annex A.13)

### 6.1 Network Architecture
```
Internet ──► [CORS/Helmet] ──► Gateway (port 4000)
                                   │
                    ┌───────────────┼───────────────┐
                    │               │               │
              Intelligence    PostgreSQL       MongoDB
             (port 8000)     (127.0.0.1:5432) (127.0.0.1:27017)
                    │               │               │
                    └───────── sentrypay-net ────────┘
                              (Docker Bridge)
```

### 6.2 Network Controls
- **Docker bridge network** isolates services (`sentrypay-net`)
- **Database ports bound to localhost** — PostgreSQL and MongoDB ports are mapped to `127.0.0.1` only in docker-compose, preventing external access from other hosts on the network
- **MongoDB authentication enabled** — `MONGO_INITDB_ROOT_USERNAME/PASSWORD` configured via env vars; connection strings include credentials with `?authSource=admin`
- **Helmet.js** applies security headers: CSP, HSTS, X-Frame-Options, X-Content-Type-Options
- **CORS** restricted to `FRONTEND_ORIGIN` only
- **Terraform VPC** defines public/private subnets with security groups
- **RDS Security Group** allows only port 5432 from within VPC CIDR

## 7. Secure Development (Annex A.14)

### 7.1 Input Validation
* **Gateway (Node.js)**
  * **Validation Library**: **Zod**
  * **Scope**: All request bodies, env vars
* **Intelligence (Python)**
  * **Validation Library**: **Pydantic**
  * **Scope**: All FastAPI request/response models

### 7.2 Injection Prevention
- **SQL Injection:** Parameterized queries only (`$1, $2, ...` in pg)
- **NoSQL Injection:** Mongoose schema-bound models, no `$where` or raw operators
- **XSS:** React JSX auto-escaping + Helmet CSP headers

### 7.3 Code Quality
- TypeScript strict mode with typed interfaces
- Python type hints throughout (PEP 484)
- Clean code naming conventions (camelCase JS, snake_case Python)

### 7.4 CI Security Gating
The CI pipeline (`.github/workflows/ci.yml`) enforces the following security gates — **all are mandatory pass** (no `continue-on-error`):

* **Secret leak detection**
  * **Tool**: **Gitleaks**
  * **Behavior**: Scans full git history; blocks merge if secrets found
* **Python dependency audit**
  * **Tool**: **pip-audit**
  * **Behavior**: Fails on high/critical vulnerabilities
* **Python static analysis**
  * **Tool**: **Bandit**
  * **Behavior**: Fails on security issues in `intelligence-service/app/`
* **Node.js dependency audit**
  * **Tool**: **npm audit**
  * **Behavior**: Fails on `--audit-level=high` for gateway and client-portal
* **Container vulnerability scan**
  * **Tool**: **Trivy**
  * **Behavior**: Filesystem scan of gateway and intelligence; fails on HIGH/CRITICAL
* **Infrastructure validation**
  * **Tool**: **Terraform**
  * **Behavior**: `fmt -check` + `validate` for IaC consistency

## 8. Security Logging & Monitoring (Annex A.12.4)

### 8.1 Log Types
* **Access Logs**
  * **Format**: **Structured JSON** (stdout)
  * **Content**: `request_id`, method, path, status, `duration_ms`, IP, user-agent
* **Inference Logs**
  * **Format**: **Structured JSON** (stdout)
  * **Content**: `request_id`, transaction ID, amount, probability, verdict
* **Forensic Logs**
  * **Format**: MongoDB (`forensic_logs`)
  * **Content**: IP, User-Agent, Device-ID, Transaction Hash, timestamp

### 8.2 Request-ID Correlation
- Every HTTP request receives a unique **`X-Request-Id`** header (UUID v4)
- If the caller provides `X-Request-Id`, it is preserved (end-to-end correlation)
- The gateway propagates the request-id to the intelligence service via the same header
- All log entries include the `request_id` field for cross-service trace correlation
- Intelligence service uses Python `contextvars.ContextVar` for thread-safe request-id propagation

### 8.3 Evidence Integrity
- Each forensic log entry includes a **SHA-256 transaction hash** computed from: `transactionId:cardId:amount:timestamp`
- This hash serves as a **tamper-detection mechanism** — any modification to the source data would produce a different hash
- MongoDB collection `forensic_logs` has an indexed `transactionHash` field for efficient forensic queries

## 9. Incident Response (Annex A.16)

### 9.1 Automated Response Flow
```
Transaction Received
    ↓
ML Inference (fraud probability)
    ↓
probability >= 0.65?
    ├── YES → fraud_alert event
    │         → Write forensic log to MongoDB
    │         → Socket.IO push to dashboard
    │         → Analyst reviews in real-time
    └── NO  → transaction_accepted event
            → Normal processing
```

### 9.2 Forensic Investigation Capability
When a fraud alert triggers, the following evidence is preserved:
1. **Transaction Record** (PostgreSQL) — full payload including raw JSON
2. **Forensic Log** (MongoDB) — IP, User-Agent, Device-ID, SHA-256 hash
3. **ML Inference Log** — fraud probability, risk reasons, timestamp
4. **Dashboard Alert** — real-time notification to analyst

## 10. Data Retention & Classification (Annex A.8)

* **Transaction Records**
  * **Classification**: Confidential
  * **Storage**: PostgreSQL
  * **Retention**: 7 years (regulatory)
* **Forensic Evidence**
  * **Classification**: Restricted
  * **Storage**: MongoDB
  * **Retention**: Indefinite (immutable)
* **ML Model Artifacts**
  * **Classification**: Internal
  * **Storage**: File system
  * **Retention**: Until next training
* **Access Logs**
  * **Classification**: Internal
  * **Storage**: stdout
  * **Retention**: Rotation policy (production)
* **JWT Tokens**
  * **Classification**: Confidential
  * **Storage**: In-memory (client)
  * **Retention**: 8 hours (auto-expire)

## 11. Compliance Requirements

- **PCI DSS** — Card data handling requires additional encryption at rest
- **GDPR** — User data (if applicable) requires consent mechanism and right to erasure
- **ISO 27001** — This document covers Annex A controls A.5-A.18

---

*Last updated: May 2026 | Next review: November 2026*
