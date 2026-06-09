# SentryPay-Nexus — Course / Mata Kuliah Mapping

Dokumen ini memetakan setiap komponen teknis SentryPay-Nexus ke mata kuliah yang relevan, menunjukkan bagaimana ekosistem ini mengintegrasikan 7 domain teknis secara substantif.

---

## 1. Internet of Things (IoT)

* **MQTT Transaction Publisher**
  * **File/Modul**: `gateway-service/src/services/mqttListener.ts`
  * **Deskripsi**: Listener MQTT yang menerima event transaksi dari IoT terminal simulator
* **Zod Schema Validation**
  * **File/Modul**: `mqttListener.ts` → `transactionEventSchema`
  * **Deskripsi**: Validasi payload sensor/device sebelum diproses
* **Device Fingerprinting**
  * **File/Modul**: `forensicLogService.ts` → `deviceId` field
  * **Deskripsi**: Tracking perangkat IoT untuk forensik

**Konsep IoT yang diterapkan:**
- Publish/subscribe messaging pattern (MQTT)
- Device-to-cloud data ingestion
- Edge data validation sebelum forward ke backend

---

## 2. Computer Networking

* **Docker Bridge Network**
  * **File/Modul**: `docker-compose.yml` → `sentrypay-net`
  * **Deskripsi**: Isolasi jaringan antar microservices
* **Localhost-bound DB Ports**
  * **File/Modul**: `docker-compose.yml` → `127.0.0.1:5432`, `127.0.0.1:27017`
  * **Deskripsi**: Pembatasan akses jaringan database
* **CORS Policy**
  * **File/Modul**: `app.ts` → `cors({ origin: env.FRONTEND_ORIGIN })`
  * **Deskripsi**: Cross-Origin Resource Sharing control
* **Rate Limiting**
  * **File/Modul**: `middleware/rateLimiter.ts`
  * **Deskripsi**: Per-IP request throttling (anti-DDoS)
* **Helmet Security Headers**
  * **File/Modul**: `app.ts` → `helmet()`
  * **Deskripsi**: HSTS, CSP, X-Frame-Options
* **VPC Architecture**
  * **File/Modul**: `infrastructure/main.tf`
  * **Deskripsi**: Public/private subnet design di AWS

**Konsep Networking yang diterapkan:**
- Network segmentation (Docker bridge, Terraform VPC)
- Firewall rules (Security Groups, localhost binding)
- Application-layer security (CORS, rate limiting, Helmet)
- Request-response protocol design (REST + WebSocket)

---

## 3. Digital Image Processing

* **Face Verification API**
  * **File/Modul**: `intelligence-service/app/vision/face_verification.py`
  * **Deskripsi**: OpenCV-based face similarity comparison
* **Image Preprocessing**
  * **File/Modul**: `face_verification.py` → `_decode_and_preprocess()`
  * **Deskripsi**: Base64 decode → grayscale → histogram equalization → face detection
* **Feature Extraction**
  * **File/Modul**: LBPH / Histogram comparison
  * **Deskripsi**: Structural similarity scoring
* **Verification Endpoint**
  * **File/Modul**: `POST /v1/vision/verify-face`
  * **Deskripsi**: REST API untuk perbandingan wajah

**Konsep DIP yang diterapkan:**
- Image preprocessing pipeline (resize, grayscale, equalization)
- Feature extraction dan similarity metrics
- Haar cascade face detection
- Threshold-based binary classification (verified/not verified)

---

## 4. Data Mining

* **Feature Engineering**
  * **File/Modul**: `intelligence-service/app/ml/data_pipeline.py`
  * **Deskripsi**: 20+ fitur diturunkan dari raw transaction data
* **XGBoost Classification**
  * **File/Modul**: `intelligence-service/app/ml/train_model.py`
  * **Deskripsi**: Gradient boosting untuk fraud detection
* **Class Imbalance Handling**
  * **File/Modul**: `train_model.py` → `scale_pos_weight`
  * **Deskripsi**: Menangani dataset imbalanced (fraud < 1%)
* **Model Inference API**
  * **File/Modul**: `POST /v1/inference/fraud`
  * **Deskripsi**: Real-time scoring via REST
* **EDA Report**
  * **File/Modul**: `data_pipeline.py` → `eda_summary.json`
  * **Deskripsi**: Automated exploratory data analysis

**Konsep Data Mining yang diterapkan:**
- Supervised classification (XGBoost)
- Feature engineering dari multi-source data (transactions + cards + users)
- Cross-validation dan hyperparameter tuning
- Model serialization dan deployment
- Handling class imbalance

---

## 5. Big Data

* **PySpark Batch Processor**
  * **File/Modul**: `intelligence-service/app/bigdata/spark_processor.py`
  * **Deskripsi**: Spark-based historical transaction analytics
* **Window Functions**
  * **File/Modul**: `spark_processor.py` → `Window.partitionBy()`
  * **Deskripsi**: Sliding-window aggregasi per card/user
* **Large Dataset Handling**
  * **File/Modul**: `data_pipeline.py` → chunked CSV reading
  * **Deskripsi**: Processing 1.2 GB transaction dataset in chunks
* **Aggregation Pipeline**
  * **File/Modul**: Spark SQL groupBy + agg
  * **Deskripsi**: Summary statistics per merchant, time period, device

**Konsep Big Data yang diterapkan:**
- Distributed computing framework (Apache Spark)
- Batch processing pattern
- Window functions untuk time-series analytics
- Scalable data pipeline design
- Schema enforcement pada large datasets

---

## 6. Digital Forensics

* **Forensic Evidence Store**
  * **File/Modul**: MongoDB `forensic_logs` collection
  * **Deskripsi**: Immutable evidence logging
* **Transaction Hashing**
  * **File/Modul**: `forensicLogService.ts` → `hashTransaction()`
  * **Deskripsi**: SHA-256 hash = `txnId:cardId:amount:timestamp`
* **Evidence Artifacts**
  * **File/Modul**: `ForensicLog` schema
  * **Deskripsi**: IP Address, User-Agent, Device-ID, Transaction Hash
* **Tamper Detection**
  * **File/Modul**: Indexed `transactionHash` field
  * **Deskripsi**: Hash comparison untuk integritas data
* **Chain of Custody**
  * **File/Modul**: Timestamped `createdAt` field
  * **Deskripsi**: Audit trail kapan evidence disimpan

**Konsep Digital Forensics yang diterapkan:**
- Evidence integrity via cryptographic hashing (SHA-256)
- Chain of custody documentation
- Immutable evidence storage
- Device/network forensic artifacts (IP, User-Agent, Device-ID)
- Indexed evidence retrieval

---

## 7. Cloud Computing

* **Infrastructure as Code**
  * **File/Modul**: `infrastructure/main.tf`
  * **Deskripsi**: Terraform provisioning AWS resources
* **VPC Design**
  * **File/Modul**: Terraform `aws_vpc`, `aws_subnet`
  * **Deskripsi**: Public + private subnet architecture
* **RDS PostgreSQL**
  * **File/Modul**: Terraform `aws_db_instance`
  * **Deskripsi**: Managed database di private subnet
* **S3 Storage**
  * **File/Modul**: Terraform `aws_s3_bucket`
  * **Deskripsi**: Forensic image storage
* **Containerization**
  * **File/Modul**: `Dockerfile` (gateway, intelligence, portal)
  * **Deskripsi**: Multi-stage Docker builds
* **Orchestration**
  * **File/Modul**: `docker-compose.yml`
  * **Deskripsi**: Multi-container deployment with health gating
* **Secret Management**
  * **File/Modul**: `*_FILE` env vars, `.env` interpolation
  * **Deskripsi**: Docker Swarm / K8s secrets support
* **CI/CD**
  * **File/Modul**: `.github/workflows/ci.yml`
  * **Deskripsi**: Automated build, test, scan pipeline

**Konsep Cloud Computing yang diterapkan:**
- IaC (Infrastructure as Code) dengan Terraform
- Container orchestration (Docker Compose)
- Secret management (env vars, Docker secrets, *_FILE pattern)
- CI/CD pipeline automation (GitHub Actions)
- Network isolation (VPC, security groups)
- Managed services (RDS, S3)

---

## Ringkasan Pemetaan

* **IoT**
  * **Komponen Utama**: MQTT pub/sub, device tracking
  * **Evidensi Kode**: `mqttListener.ts`, `forensicLogService.ts`
* **Computer Networking**
  * **Komponen Utama**: Docker networking, CORS, rate limiting, VPC
  * **Evidensi Kode**: `docker-compose.yml`, `app.ts`, `main.tf`
* **Digital Image Processing**
  * **Komponen Utama**: OpenCV face verification
  * **Evidensi Kode**: `face_verification.py`
* **Data Mining**
  * **Komponen Utama**: XGBoost fraud detection pipeline
  * **Evidensi Kode**: `data_pipeline.py`, `train_model.py`
* **Big Data**
  * **Komponen Utama**: PySpark batch analytics
  * **Evidensi Kode**: `spark_processor.py`
* **Digital Forensics**
  * **Komponen Utama**: SHA-256 hashing, MongoDB evidence store
  * **Evidensi Kode**: `forensicLogService.ts`, MongoDB schema
* **Cloud Computing**
  * **Komponen Utama**: Terraform IaC, Docker, CI/CD
  * **Evidensi Kode**: `main.tf`, `Dockerfile`, `ci.yml`
