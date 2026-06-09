# SentryPay-Nexus Ecosystem

SentryPay-Nexus is my personal experimental project building an end-to-end distributed fraud detection platform. It is designed to demonstrate concepts, architecture, and implementations across seven core technical domains: IoT (Simulation via MQTT), Digital Image Processing (Classical CV with OpenCV), Data Mining, Big Data, Computer Networking, Digital Forensics, and Cloud Computing.

> **Note**: Refer to `docs/COURSE_MAPPING.md` for a detailed breakdown of how each component aligns with specific academic and technical domains.

---



---

## Project Structure

```text
Sentrypay/
├── gateway-service/          # Node.js + TypeScript API gateway
├── intelligence-service/     # Python + FastAPI ML & computer vision services
├── client-portal/            # React + Tailwind real-time dashboard
├── infrastructure/           # Terraform IaC configurations for AWS deployment
├── tests/e2e/                # End-to-end integration and smoke testing suite
├── scripts/                  # PowerShell automation scripts
├── docs/                     # Compliance and architectural documentation
├── docker-compose.yml        # Multi-service container orchestration
└── .github/workflows/ci.yml  # Continuous Integration pipeline
```

---

## Deployment Prerequisites

Ensure the following tools are installed in your environment prior to deployment:

* **Docker Engine & Compose** (v24+): Container orchestration
* **Node.js** (20 LTS): Gateway service and client portal
* **Python** (3.11): Intelligence service and model training
* **PowerShell** (5.1+ / 7+): Execution of automation scripts

---

## Installation & Deployment Guide

Follow these instructions sequentially to configure, build, and deploy the SentryPay-Nexus platform from a clean repository clone.

### Step 1: Clone the Repository
```bash
git clone <repository-url>
cd Sentrypay
```

### Step 2: Download Required Datasets
Due to storage constraints, the large training datasets are excluded from version control. Download the required datasets from the [Kaggle Transactions Fraud Dataset](https://www.kaggle.com/datasets/computingvictor/transactions-fraud-datasets) and place them directly in the repository root:

* `transactions_data.csv`
* `cards_data.csv`
* `users_data.csv`
* `train_fraud_labels.json`

### Step 3: Environment Configuration
Generate secure configuration files based on the provided templates.

1. Create the root Docker Compose environment file:
   ```bash
   cp .env.example .env
   ```
2. Create the Gateway Service environment file:
   ```bash
   cd gateway-service
   cp .env.example .env
   cd ..
   ```

Generate secure cryptographic secrets and populate the `.env` files accordingly:
```powershell
# Generate a 32-byte JWT Secret
openssl rand -base64 32

# Generate secure database passwords
openssl rand -base64 24

# Generate a bcrypt hash for the demo 'analyst' account
node -e "require('bcryptjs').hash('SentryPay2026!',10).then(h=>console.log(h))"
```
**Important:** When placing bcrypt hashes in `.env` files parsed by Docker Compose, escape all `$` characters as `$$` (e.g., `$$2a$$10$$...`).

### Step 4: Model Training Pipeline
The repository does not store pre-trained model artifacts. You must execute the training pipeline to generate the `xgboost_fraud_model.json` artifact required by the Intelligence Service.

```powershell
.\scripts\run_training.ps1
```
Upon successful execution, the model artifacts will be automatically placed in the `intelligence-service/models/` directory.

### Step 5: Service Orchestration
Deploy the entire application stack utilizing Docker Compose. This single command initializes the databases, message brokers, gateway, intelligence API, and frontend portal.

```bash
docker-compose up --build -d
```

### Step 6: System Verification
Access the deployed services via the following endpoints:

* **Client Portal (Dashboard):** `http://localhost:5173`
* **Gateway API:** `http://localhost:4000`
* **Intelligence API:** `http://localhost:8000`

Verify operational status by checking the health endpoints:
```bash
curl http://localhost:4000/health
curl http://localhost:8000/health
```

---

## Security & Observability

### Structured Logging & Correlation
All microservices emit strictly formatted, single-line JSON logs to standard output, engineered for seamless ingestion by centralized logging platforms (e.g., ELK Stack, Datadog). 

Every incoming request is assigned a unique `X-Request-Id` at the API Gateway. This identifier is propagated across all downstream service boundaries, ensuring complete end-to-end trace correlation in the logs.

### Forensic Auditing
Transactions identified as anomalous trigger the creation of immutable forensic records within MongoDB. These records encompass:
* Cryptographic SHA-256 transaction hashes for tamper detection
* Origin IP address, User-Agent, and Device-ID signatures
* Calculated fraud probability scores and algorithmic risk factors

---

## Testing & Validation

### Continuous Integration (CI)
The repository enforces a rigorous automated CI pipeline upon code submission, consisting of:
1. **Secret Detection:** Gitleaks scans for exposed credentials.
2. **Static Analysis & Dependency Audits:** Bandit and pip-audit (Python), npm audit (Node.js), and Trivy container scanning.
3. **Automated Testing:** Execution of pytest and Jest suites.
4. **Infrastructure Validation:** Terraform format and configuration validation.

### End-to-End Validation
To execute the automated system smoke test against a running deployment:
```powershell
# Ensure services are running first
cd tests/e2e
npm install
cd ../..
$env:DEMO_PASSWORD = "SentryPay2026!"
node tests/e2e/run_e2e.js
```
The test verifies authentication, transaction submission, and real-time Socket.IO event propagation.

---

## Compliance Documentation

The platform adheres strictly to documented security frameworks and risk management protocols.

* **Security Policy** (`docs/SECURITY_POLICY.md`): ISO 27001-aligned technical controls
* **Risk Assessment** (`docs/RISK_ASSESSMENT.md`): Comprehensive risk register and heat map
* **Course Mapping** (`docs/COURSE_MAPPING.md`): Academic and technical domain alignment
* **Data Provenance** (`docs/data_provenance.md`): Dataset origin, lineage, and privacy handling
