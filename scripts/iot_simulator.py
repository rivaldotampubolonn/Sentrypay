"""
SentryPay-Nexus — IoT Payment Terminal Simulator
=================================================

Simulates an edge IoT payment terminal (like an ESP32-based POS device)
that reads card swipe events and publishes transaction data to the
MQTT broker for processing by the gateway service.

Demonstrates IoT concepts:
  - Edge device simulation with sensor data generation
  - MQTT publish/subscribe protocol (lightweight IoT messaging)
  - Device telemetry (heartbeat, status, diagnostics)
  - Edge-side data validation before transmission
  - Configurable device identity and location

Usage:
    pip install paho-mqtt
    python iot_simulator.py                          # default 5 transactions
    python iot_simulator.py --count 20 --interval 2  # 20 txns, 2s apart
    python iot_simulator.py --burst                   # rapid burst of 10
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

try:
    import paho.mqtt.client as mqtt
except ImportError:
    print("ERROR: paho-mqtt is required. Install with: pip install paho-mqtt")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883
MQTT_TOPIC_TRANSACTIONS = "sentrypay/transactions"
MQTT_TOPIC_TELEMETRY = "sentrypay/telemetry"

# Simulated merchant pool (name, MCC code, typical amount range)
MERCHANTS = [
    ("Starbucks Coffee", 5812, 3.50, 15.00),
    ("Shell Gas Station", 5541, 20.00, 80.00),
    ("Amazon.com", 5942, 10.00, 500.00),
    ("Walmart Supercenter", 5411, 15.00, 300.00),
    ("Netflix Subscription", 4899, 9.99, 19.99),
    ("Uber Ride", 4121, 5.00, 45.00),
    ("Apple Store", 5732, 29.00, 2500.00),
    ("Local Restaurant", 5812, 12.00, 120.00),
    ("Pharmacy CVS", 5912, 5.00, 80.00),
    ("International Wire Transfer", 4829, 500.00, 10000.00),  # high-risk MCC
    ("Crypto Exchange", 6211, 100.00, 5000.00),               # high-risk MCC
    ("ATM Withdrawal", 6011, 20.00, 1000.00),                 # high-risk MCC
]

# Simulated geo locations (city, lat, lon)
LOCATIONS = [
    ("Jakarta", -6.2088, 106.8456),
    ("Surabaya", -7.2575, 112.7521),
    ("Bandung", -6.9175, 107.6191),
    ("Medan", 3.5952, 98.6722),
    ("Semarang", -6.9932, 110.4203),
    ("Singapore", 1.3521, 103.8198),
    ("Tokyo", 35.6762, 139.6503),
    ("New York", 40.7128, -74.0060),
]


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------
@dataclass
class DeviceConfig:
    """Represents an IoT payment terminal device."""
    device_id: str = field(default_factory=lambda: f"POS-{uuid.uuid4().hex[:8].upper()}")
    firmware_version: str = "2.4.1"
    location_label: str = "Jakarta"
    latitude: float = -6.2088
    longitude: float = 106.8456
    battery_level: float = 100.0
    uptime_seconds: int = 0

    def degrade_battery(self) -> None:
        """Simulate battery drain per transaction."""
        self.battery_level = max(0.0, self.battery_level - random.uniform(0.1, 0.5))

    def tick_uptime(self, seconds: int) -> None:
        self.uptime_seconds += seconds


@dataclass
class CardSwipeEvent:
    """Raw sensor data from a simulated card swipe."""
    card_id: str
    user_id: str
    swipe_type: str  # "chip", "swipe", "contactless"
    raw_amount: float
    merchant_name: str
    mcc: int
    latitude: float
    longitude: float
    timestamp: str


def _generate_card_id() -> str:
    return f"{random.randint(1000,9999)}"


def _generate_user_id() -> str:
    return f"{random.randint(1, 2000)}"


# ---------------------------------------------------------------------------
# Edge Processing (validation before publish — IoT best practice)
# ---------------------------------------------------------------------------
def validate_swipe_event(event: CardSwipeEvent) -> tuple[bool, str]:
    """
    Edge-side validation — filter out invalid data BEFORE sending
    to the cloud. This is a core IoT pattern: process at the edge
    to reduce bandwidth and protect backend from garbage data.
    """
    if event.raw_amount <= 0:
        return False, "Invalid amount: must be positive"
    if event.raw_amount > 50000:
        return False, f"Amount {event.raw_amount} exceeds terminal limit"
    if not event.card_id:
        return False, "Missing card_id from swipe sensor"
    if not event.merchant_name:
        return False, "Missing merchant from POS config"
    if abs(event.latitude) > 90 or abs(event.longitude) > 180:
        return False, "Invalid GPS coordinates from location sensor"
    return True, "OK"


def build_transaction_payload(
    event: CardSwipeEvent,
    device: DeviceConfig,
) -> dict[str, Any]:
    """
    Transform raw sensor event into gateway-compatible payload.
    This is the edge-to-cloud data transformation step.
    """
    return {
        "transactionId": str(uuid.uuid4()),
        "userId": event.user_id,
        "deviceId": device.device_id,
        "cardId": event.card_id,
        "amount": round(event.raw_amount, 2),
        "merchant": event.merchant_name,
        "mcc": event.mcc,
        "currency": "USD",
        "ipAddress": f"192.168.{random.randint(1,254)}.{random.randint(1,254)}",
        "userAgent": f"SentryPay-IoT-Terminal/{device.firmware_version}",
        "latitude": event.latitude,
        "longitude": event.longitude,
        "timestamp": event.timestamp,
    }


def build_telemetry_payload(device: DeviceConfig) -> dict[str, Any]:
    """
    Device telemetry report — standard IoT heartbeat pattern.
    Sent periodically so the backend knows the device is alive.
    """
    return {
        "deviceId": device.device_id,
        "firmwareVersion": device.firmware_version,
        "batteryLevel": round(device.battery_level, 1),
        "uptimeSeconds": device.uptime_seconds,
        "locationLabel": device.location_label,
        "latitude": device.latitude,
        "longitude": device.longitude,
        "cpuTemperature": round(random.uniform(35.0, 65.0), 1),
        "memoryUsagePercent": round(random.uniform(20.0, 80.0), 1),
        "networkSignalDbm": random.randint(-80, -30),
        "status": "healthy" if device.battery_level > 10 else "low_battery",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Simulator Core
# ---------------------------------------------------------------------------
def simulate_card_swipe(device: DeviceConfig) -> CardSwipeEvent:
    """Simulate a card being swiped/tapped on the terminal sensor."""
    merchant_name, mcc, min_amt, max_amt = random.choice(MERCHANTS)
    _, lat, lon = random.choice(LOCATIONS)

    # 15% chance of using the device's own location (normal behavior)
    # 85% chance of random location (simulates diverse transaction origins)
    if random.random() < 0.15:
        lat, lon = device.latitude, device.longitude

    # Simulate different swipe types (chip is most common)
    swipe_type = random.choices(
        ["chip", "swipe", "contactless"],
        weights=[50, 20, 30],
        k=1,
    )[0]

    return CardSwipeEvent(
        card_id=_generate_card_id(),
        user_id=_generate_user_id(),
        swipe_type=swipe_type,
        raw_amount=round(random.uniform(min_amt, max_amt), 2),
        merchant_name=merchant_name,
        mcc=mcc,
        latitude=lat,
        longitude=lon,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


def run_simulator(
    broker: str = MQTT_BROKER,
    port: int = MQTT_PORT,
    count: int = 5,
    interval: float = 3.0,
) -> None:
    """Main simulator loop — connect to MQTT and publish transactions."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
    )
    logger = logging.getLogger("iot-simulator")

    # Initialize virtual IoT device
    city, lat, lon = random.choice(LOCATIONS)
    device = DeviceConfig(location_label=city, latitude=lat, longitude=lon)

    logger.info("╔══════════════════════════════════════════════════════════╗")
    logger.info("║       SentryPay-Nexus IoT Terminal Simulator            ║")
    logger.info("╠══════════════════════════════════════════════════════════╣")
    logger.info("║  Device ID    : %-38s ║", device.device_id)
    logger.info("║  Firmware     : %-38s ║", device.firmware_version)
    logger.info("║  Location     : %-38s ║", f"{device.location_label} ({device.latitude:.4f}, {device.longitude:.4f})")
    logger.info("║  MQTT Broker  : %-38s ║", f"{broker}:{port}")
    logger.info("║  Transactions : %-38s ║", f"{count} @ {interval}s interval")
    logger.info("╚══════════════════════════════════════════════════════════╝")

    # Connect to MQTT broker
    client = mqtt.Client(
        client_id=f"sentrypay-iot-{device.device_id}",
        protocol=mqtt.MQTTv311,
    )

    def on_connect(client: mqtt.Client, userdata: Any, flags: Any, rc: int) -> None:
        if rc == 0:
            logger.info("✓ Connected to MQTT broker")
        else:
            logger.error("✗ MQTT connection failed (rc=%d)", rc)

    def on_publish(client: mqtt.Client, userdata: Any, mid: int) -> None:
        logger.debug("Message published (mid=%d)", mid)

    client.on_connect = on_connect
    client.on_publish = on_publish

    try:
        client.connect(broker, port, keepalive=60)
        client.loop_start()
        time.sleep(1)  # Wait for connection

        # Publish initial telemetry (device boot)
        telemetry = build_telemetry_payload(device)
        client.publish(MQTT_TOPIC_TELEMETRY, json.dumps(telemetry), qos=1)
        logger.info("📡 Telemetry sent: battery=%.1f%%, status=%s", 
                     telemetry["batteryLevel"], telemetry["status"])

        # Transaction loop
        published = 0
        rejected = 0

        for i in range(count):
            # Simulate card swipe on terminal sensor
            swipe = simulate_card_swipe(device)
            logger.info("💳 Card swipe #%d: %s at %s ($%.2f) [%s]",
                         i + 1, swipe.card_id, swipe.merchant_name,
                         swipe.raw_amount, swipe.swipe_type)

            # Edge validation (IoT best practice — filter at edge)
            valid, reason = validate_swipe_event(swipe)
            if not valid:
                logger.warning("⛔ Rejected at edge: %s", reason)
                rejected += 1
                continue

            # Build and publish transaction
            payload = build_transaction_payload(swipe, device)
            result = client.publish(
                MQTT_TOPIC_TRANSACTIONS,
                json.dumps(payload),
                qos=1,
            )
            published += 1

            logger.info("📤 Published txn %s → %s (amount=$%.2f, mcc=%d)",
                         payload["transactionId"][:8], MQTT_TOPIC_TRANSACTIONS,
                         payload["amount"], payload["mcc"])

            # Update device state
            device.degrade_battery()
            device.tick_uptime(int(interval))

            # Send telemetry every 5 transactions
            if published % 5 == 0:
                telemetry = build_telemetry_payload(device)
                client.publish(MQTT_TOPIC_TELEMETRY, json.dumps(telemetry), qos=1)
                logger.info("📡 Telemetry: battery=%.1f%%, temp=%.1f°C, signal=%ddBm",
                             telemetry["batteryLevel"],
                             telemetry["cpuTemperature"],
                             telemetry["networkSignalDbm"])

            if i < count - 1:
                time.sleep(interval)

        # Final summary
        logger.info("─" * 58)
        logger.info("✅ Simulation complete: %d published, %d rejected", published, rejected)
        logger.info("   Device battery: %.1f%% | Uptime: %ds", 
                     device.battery_level, device.uptime_seconds)

    except KeyboardInterrupt:
        logger.info("Simulation interrupted by user")
    except Exception as exc:
        logger.error("Simulation failed: %s", exc)
    finally:
        client.loop_stop()
        client.disconnect()
        logger.info("MQTT connection closed")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="SentryPay-Nexus IoT Payment Terminal Simulator",
    )
    parser.add_argument(
        "--broker", default=MQTT_BROKER,
        help=f"MQTT broker hostname (default: {MQTT_BROKER})",
    )
    parser.add_argument(
        "--port", type=int, default=MQTT_PORT,
        help=f"MQTT broker port (default: {MQTT_PORT})",
    )
    parser.add_argument(
        "--count", type=int, default=5,
        help="Number of transactions to simulate (default: 5)",
    )
    parser.add_argument(
        "--interval", type=float, default=3.0,
        help="Seconds between transactions (default: 3.0)",
    )
    parser.add_argument(
        "--burst", action="store_true",
        help="Rapid burst mode: 10 transactions with 0.5s interval",
    )

    args = parser.parse_args()

    if args.burst:
        args.count = 10
        args.interval = 0.5

    run_simulator(
        broker=args.broker,
        port=args.port,
        count=args.count,
        interval=args.interval,
    )
