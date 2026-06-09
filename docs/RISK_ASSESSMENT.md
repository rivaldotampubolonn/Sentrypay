# SentryPay-Nexus — Risk Assessment

*ISO 27001:2022 §6.1 | Version 2.0 | May 2026*

---

## 1. Purpose

This document identifies, analyzes, and evaluates information security risks for the SentryPay-Nexus platform. Each risk is assessed for likelihood and impact, with existing controls and residual risk documented.

## 2. Risk Assessment Methodology

- **Likelihood Scale:** 1 (Rare) → 5 (Almost Certain)
- **Impact Scale:** 1 (Negligible) → 5 (Critical)
- **Risk Score:** Likelihood × Impact
- **Risk Level:** Low (1-6) | Medium (7-12) | High (13-19) | Critical (20-25)

## 3. Asset Inventory

* **A-001**
  * **Asset**: Transaction Database (PostgreSQL)
  * **Category**: Data Store
  * **Owner**: Platform Team
  * **Classification**: Confidential
* **A-002**
  * **Asset**: Forensic Evidence (MongoDB)
  * **Category**: Data Store
  * **Owner**: Security Team
  * **Classification**: Restricted
* **A-003**
  * **Asset**: XGBoost Fraud Model
  * **Category**: ML Artifact
  * **Owner**: Data Science Team
  * **Classification**: Internal
* **A-004**
  * **Asset**: JWT Signing Key
  * **Category**: Cryptographic Key
  * **Owner**: Platform Team
  * **Classification**: Restricted
* **A-005**
  * **Asset**: Gateway Service
  * **Category**: Application
  * **Owner**: Platform Team
  * **Classification**: Internal
* **A-006**
  * **Asset**: Intelligence Service
  * **Category**: Application
  * **Owner**: Data Science Team
  * **Classification**: Internal
* **A-007**
  * **Asset**: Client Portal
  * **Category**: Application
  * **Owner**: Frontend Team
  * **Classification**: Public
* **A-008**
  * **Asset**: MQTT Broker (HiveMQ)
  * **Category**: Infrastructure
  * **Owner**: External (SaaS)
  * **Classification**: Internal
* **A-009**
  * **Asset**: Docker Host
  * **Category**: Infrastructure
  * **Owner**: DevOps Team
  * **Classification**: Internal
* **A-010**
  * **Asset**: AWS Infrastructure (Terraform)
  * **Category**: Cloud
  * **Owner**: DevOps Team
  * **Classification**: Internal
* **A-011**
  * **Asset**: Source Code Repository
  * **Category**: Code
  * **Owner**: Platform Team
  * **Classification**: Internal

## 4. Risk Register

### R-001: Brute Force Authentication Attack

* **Threat**: Attacker attempts credential stuffing on `/api/auth/login`
* **Affected Assets**: A-005 (Gateway), A-001 (PostgreSQL)
* **Likelihood**: 4 (Likely)
* **Impact**: 4 (Major)
* **Risk Score**: **16 (High)**
* **Existing Controls**: bcrypt hashing (cost 10), Rate limiting (10 req/min on auth), JWT token expiry (8h)
* **Residual Risk**: **Medium** — rate limiting reduces attack surface, but no account lockout
* **Recommended**: Add account lockout after 5 failed attempts

---

### R-002: SQL Injection via Transaction Payload

* **Threat**: Malicious SQL in transaction fields (merchant, device_id)
* **Affected Assets**: A-001 (PostgreSQL)
* **Likelihood**: 2 (Unlikely)
* **Impact**: 5 (Critical)
* **Risk Score**: **10 (Medium)**
* **Existing Controls**: Parameterized queries (`$1, $2, ...`), Zod input validation, Type enforcement
* **Residual Risk**: **Low** — parameterized queries eliminate injection vector

---

### R-003: Unauthorized Access to Forensic Evidence

* **Threat**: Attacker accesses MongoDB forensic logs containing IP addresses and device fingerprints
* **Affected Assets**: A-002 (MongoDB)
* **Likelihood**: 2 (Unlikely)
* **Impact**: 4 (Major)
* **Risk Score**: **8 (Medium)**
* **Existing Controls**: Docker network isolation, No public MongoDB exposure in production Terraform, MongoDB authentication enabled (`MONGO_INITDB_ROOT_USERNAME/PASSWORD`), MongoDB port bound to `127.0.0.1` in docker-compose
* **Residual Risk**: **Low** — authentication + localhost binding significantly reduces attack surface
* **Status**: Mitigated (v2.0) — Mongo auth and localhost port binding implemented

---

### R-004: Model Poisoning / Tampering

* **Threat**: Attacker modifies `xgboost_fraud_model.json` to produce false negatives
* **Affected Assets**: A-003 (ML Model), A-006 (Intelligence Service)
* **Likelihood**: 2 (Unlikely)
* **Impact**: 5 (Critical)
* **Risk Score**: **10 (Medium)**
* **Existing Controls**: Docker volume mount (read-only datasets), Model metadata checksum
* **Residual Risk**: **Medium** — no file integrity monitoring on model files
* **Recommended**: Add SHA-256 checksum verification at model load time

---

### R-005: MQTT Message Interception

* **Threat**: Man-in-the-middle intercepts transaction data on MQTT broker
* **Affected Assets**: A-008 (MQTT Broker)
* **Likelihood**: 3 (Possible)
* **Impact**: 3 (Moderate)
* **Risk Score**: **9 (Medium)**
* **Existing Controls**: Zod validation on message receipt (rejects tampered payloads)
* **Residual Risk**: **Medium** — using `mqtt://` (unencrypted) in dev
* **Recommended**: Use `mqtts://` (TLS) in production, add MQTT client certificates

---

### R-006: DDoS on Gateway API

* **Threat**: Volumetric attack flooding the gateway with requests
* **Affected Assets**: A-005 (Gateway)
* **Likelihood**: 3 (Possible)
* **Impact**: 3 (Moderate)
* **Risk Score**: **9 (Medium)**
* **Existing Controls**: Rate limiting (100 req/min general, 30 req/min transactions), Helmet security headers
* **Residual Risk**: **Low** — rate limiting with per-IP tracking active

---

### R-007: JWT Token Theft

* **Threat**: Stolen JWT token used by unauthorized party
* **Affected Assets**: A-004 (JWT Key), A-005 (Gateway)
* **Likelihood**: 2 (Unlikely)
* **Impact**: 4 (Major)
* **Risk Score**: **8 (Medium)**
* **Existing Controls**: 8-hour token expiry, HMAC-SHA256 signing, Helmet HSTS (prevents downgrade)
* **Residual Risk**: **Low** — short expiry limits exposure window
* **Recommended**: Add token revocation list (blacklist) for logout

---

### R-008: Data Breach via Exposed Database Port

* **Threat**: PostgreSQL port 5432 accessible from external network
* **Affected Assets**: A-001 (PostgreSQL)
* **Likelihood**: 2 (Unlikely)
* **Impact**: 5 (Critical)
* **Risk Score**: **10 (Medium)**
* **Existing Controls**: Terraform RDS in private subnet, RDS Security Group (VPC-only ingress), Docker-compose ports bound to `127.0.0.1` (localhost only), MongoDB port also bound to `127.0.0.1`
* **Residual Risk**: **Low** — localhost binding prevents network-level access; Terraform ensures private subnet in production
* **Status**: Mitigated (v2.0) — DB ports restricted to localhost in docker-compose

---

### R-009: Secret Leak in Version Control

* **Threat**: Hardcoded secrets (JWT key, DB passwords, bcrypt hashes) committed to Git repository
* **Affected Assets**: A-004 (JWT Key), A-001 (PostgreSQL), A-011 (Source Code)
* **Likelihood**: 2 (Unlikely)
* **Impact**: 5 (Critical)
* **Risk Score**: **10 (Medium)**
* **Existing Controls**: `.env.example` files contain placeholder values only (no real secrets), `.env` and `.env.local` in `.gitignore`, Docker-compose uses `${VAR}` interpolation from `.env` (not hardcoded), **Gitleaks** CI gate scans full git history and blocks merge on detection, Docker Secrets `*_FILE` support for production environments
* **Residual Risk**: **Low** — CI-enforced secret scanning + placeholder-only templates
* **Status**: Mitigated (v2.0) — secrets removed from compose, gitleaks CI mandatory

---

## 5. Risk Heat Map

```
              Impact
         1    2    3    4    5
    5  │    │    │    │    │    │
    4  │    │    │    │R001│    │
L   3  │    │    │R005│    │    │
i      │    │    │R006│    │    │
k   2  │    │    │    │R003│R002│
e      │    │    │    │R007│R004│
       │    │    │    │    │R008│
       │    │    │    │    │R009│
    1  │    │    │    │    │    │
```

## 6. Risk Treatment Summary

* **Critical (20-25)**
  * **Count**: 0
  * **Treatment**: N/A
* **High (13-19)**
  * **Count**: 1
  * **Treatment**: R-001 (rate limited, recommend account lockout)
* **Medium (7-12)**
  * **Count**: 7
  * **Treatment**: R-002–R-007, R-009 monitored with existing controls
* **Low (1-6)**
  * **Count**: 1
  * **Treatment**: Accepted

### Changes in v2.0

* **R-003 (MongoDB access)**
  * **Previous**: Medium (L3×I4=12)
  * **Current**: Medium (L2×I4=8)
  * **Change**: ↓ Mongo auth + localhost binding
* **R-008 (DB port exposure)**
  * **Previous**: High (L3×I5=15)
  * **Current**: Medium (L2×I5=10)
  * **Change**: ↓ Ports bound to 127.0.0.1
* **R-009 (Secret leak)**
  * **Previous**: *New*
  * **Current**: Medium (L2×I5=10)
  * **Change**: Gitleaks + placeholder .env

## 7. Review Schedule

- **Next risk assessment:** November 2026
- **Trigger events for immediate review:** Security incident, major architecture change, new data source

---

*Approved by: Security Team | Date: May 2026*
