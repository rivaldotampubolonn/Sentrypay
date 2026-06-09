"""
SentryPay-Nexus — Facial Verification Module (OpenCV)
=====================================================

Performs identity verification by comparing a probe face image against
a reference image using a multi-stage computer vision pipeline.

Demonstrates Digital Image Processing concepts:
  - Face Detection: Haar Cascade classifier for face region extraction
  - Preprocessing Pipeline: resize, histogram equalization, Gaussian blur
  - Feature Extraction: ORB keypoint detection and descriptor computation
  - Feature Matching: BFMatcher with Hamming distance + cross-check
  - Geometric Verification: RANSAC-based homography for outlier rejection
  - Similarity Scoring: quality-filtered match ratio with threshold

Pipeline:
  Input (Base64) → Decode → Face Detection → Crop → Preprocessing
    → Grayscale → Histogram Equalization → Gaussian Blur
    → ORB Feature Extraction → BF Matching → RANSAC Filtering
    → Similarity Score → Verified / Denied
"""

from __future__ import annotations

import base64
import logging
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Haar Cascade model path (bundled with OpenCV)
# ---------------------------------------------------------------------------
_CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
_face_cascade = cv2.CascadeClassifier(_CASCADE_PATH)

# Preprocessing constants
_TARGET_SIZE = (256, 256)
_GAUSSIAN_KERNEL = (5, 5)
_ORB_FEATURES = 800
_MATCH_DISTANCE_THRESHOLD = 45
_RANSAC_REPROJ_THRESHOLD = 5.0
_MIN_RANSAC_MATCHES = 4


@dataclass(frozen=True)
class FaceVerificationResult:
    verified: bool
    similarity_score: float
    threshold: float
    face_detected_probe: bool = True
    face_detected_reference: bool = True
    match_count: int = 0
    inlier_count: int = 0


# ---------------------------------------------------------------------------
# Stage 1: Image Decoding
# ---------------------------------------------------------------------------
def _decode_image(image_base64: str) -> np.ndarray:
    """Decode a base64-encoded image into an OpenCV BGR matrix."""
    image_bytes = base64.b64decode(image_base64)
    array = np.frombuffer(image_bytes, dtype=np.uint8)
    decoded = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if decoded is None:
        raise ValueError("Could not decode input image")
    return decoded


# ---------------------------------------------------------------------------
# Stage 2: Face Detection (Haar Cascade)
# ---------------------------------------------------------------------------
def _detect_and_crop_face(image: np.ndarray) -> tuple[np.ndarray, bool]:
    """
    Detect the largest face in the image using Haar Cascade classifier
    and crop to the face region. If no face is detected, returns the
    original image with a False flag.
    
    Haar Cascade is a classical ML-based object detection method that
    uses integral images and AdaBoost-trained cascaded classifiers.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    faces = _face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(30, 30),
        flags=cv2.CASCADE_SCALE_IMAGE,
    )

    if len(faces) == 0:
        logger.warning("No face detected — using full image as fallback")
        return image, False

    # Select the largest detected face (by area)
    largest = max(faces, key=lambda rect: rect[2] * rect[3])
    x, y, w, h = largest

    # Add 20% padding around the face for context
    pad_x = int(w * 0.2)
    pad_y = int(h * 0.2)
    x1 = max(0, x - pad_x)
    y1 = max(0, y - pad_y)
    x2 = min(image.shape[1], x + w + pad_x)
    y2 = min(image.shape[0], y + h + pad_y)

    cropped = image[y1:y2, x1:x2]
    logger.info("Face detected at (%d,%d,%d,%d), cropped to %dx%d",
                x, y, w, h, cropped.shape[1], cropped.shape[0])
    return cropped, True


# ---------------------------------------------------------------------------
# Stage 3: Preprocessing Pipeline
# ---------------------------------------------------------------------------
def _preprocess(image: np.ndarray) -> np.ndarray:
    """
    Apply a standardized preprocessing pipeline to normalize the image
    before feature extraction. Each step addresses a specific challenge:
    
    1. Resize → uniform dimensions for consistent feature count
    2. Grayscale → reduce to single channel (intensity only)
    3. Histogram Equalization → normalize brightness/contrast
       (CLAHE variant for adaptive local equalization)
    4. Gaussian Blur → reduce high-frequency noise
    """
    # Step 1: Resize to standard dimensions
    resized = cv2.resize(image, _TARGET_SIZE, interpolation=cv2.INTER_AREA)

    # Step 2: Convert to grayscale
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

    # Step 3: CLAHE (Contrast Limited Adaptive Histogram Equalization)
    # Better than global histogram equalization for faces because it
    # preserves local contrast (shadows, highlights on face structure)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    equalized = clahe.apply(gray)

    # Step 4: Gaussian blur to reduce noise
    blurred = cv2.GaussianBlur(equalized, _GAUSSIAN_KERNEL, sigmaX=0)

    return blurred


# ---------------------------------------------------------------------------
# Stage 4: Feature Extraction (ORB)
# ---------------------------------------------------------------------------
def _extract_features(
    preprocessed: np.ndarray,
) -> tuple[list[cv2.KeyPoint], np.ndarray | None]:
    """
    Extract ORB (Oriented FAST and Rotated BRIEF) features.
    
    ORB is chosen over SIFT/SURF because:
      - Patent-free (SIFT/SURF have patent restrictions)
      - Fast computation suitable for real-time inference
      - Rotation-invariant (oriented keypoints)
      - Scale-invariant (image pyramid)
      - Binary descriptors enable efficient Hamming distance matching
    """
    orb = cv2.ORB_create(nfeatures=_ORB_FEATURES)
    keypoints, descriptors = orb.detectAndCompute(preprocessed, None)
    logger.debug("ORB extracted %d keypoints", len(keypoints) if keypoints else 0)
    return keypoints or [], descriptors


# ---------------------------------------------------------------------------
# Stage 5: Feature Matching + RANSAC Geometric Verification
# ---------------------------------------------------------------------------
def _match_and_verify(
    kp1: list[cv2.KeyPoint],
    des1: np.ndarray | None,
    kp2: list[cv2.KeyPoint],
    des2: np.ndarray | None,
) -> tuple[int, int]:
    """
    Match features using Brute-Force Hamming matcher, then apply
    RANSAC-based homography estimation to reject geometric outliers.
    
    RANSAC (Random Sample Consensus) fits a perspective transformation
    between matched keypoints, discarding matches that don't conform
    to the geometric model. This dramatically reduces false matches.
    
    Returns (total_quality_matches, inlier_count_after_ransac).
    """
    if des1 is None or des2 is None or len(kp1) < 4 or len(kp2) < 4:
        return 0, 0

    # Brute-force matching with cross-check
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    raw_matches = matcher.match(des1, des2)

    if not raw_matches:
        return 0, 0

    # Filter by distance threshold
    quality_matches = sorted(
        [m for m in raw_matches if m.distance < _MATCH_DISTANCE_THRESHOLD],
        key=lambda m: m.distance,
    )

    if len(quality_matches) < _MIN_RANSAC_MATCHES:
        return len(quality_matches), len(quality_matches)

    # RANSAC homography estimation for geometric verification
    src_pts = np.float32(
        [kp1[m.queryIdx].pt for m in quality_matches]
    ).reshape(-1, 1, 2)
    dst_pts = np.float32(
        [kp2[m.trainIdx].pt for m in quality_matches]
    ).reshape(-1, 1, 2)

    _, mask = cv2.findHomography(
        src_pts, dst_pts,
        method=cv2.RANSAC,
        ransacReprojThreshold=_RANSAC_REPROJ_THRESHOLD,
    )

    inlier_count = int(mask.sum()) if mask is not None else len(quality_matches)

    logger.info("Matching: %d raw → %d quality → %d RANSAC inliers",
                len(raw_matches), len(quality_matches), inlier_count)

    return len(quality_matches), inlier_count


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def verify_face(
    probe_image_base64: str,
    reference_image_base64: str,
    threshold: float = 0.45,
) -> FaceVerificationResult:
    """
    Full face verification pipeline:
      Decode → Detect Face → Crop → Preprocess → Extract → Match → Score
    
    Args:
        probe_image_base64: Base64-encoded probe image
        reference_image_base64: Base64-encoded reference image
        threshold: Similarity threshold for positive verification
    
    Returns:
        FaceVerificationResult with verification decision and diagnostics
    """
    # Stage 1: Decode images
    probe_raw = _decode_image(probe_image_base64)
    reference_raw = _decode_image(reference_image_base64)

    # Stage 2: Face detection
    probe_face, probe_detected = _detect_and_crop_face(probe_raw)
    reference_face, reference_detected = _detect_and_crop_face(reference_raw)

    # Stage 3: Preprocessing
    probe_processed = _preprocess(probe_face)
    reference_processed = _preprocess(reference_face)

    # Stage 4: Feature extraction
    kp1, des1 = _extract_features(probe_processed)
    kp2, des2 = _extract_features(reference_processed)

    if not kp1 or not kp2:
        return FaceVerificationResult(
            verified=False,
            similarity_score=0.0,
            threshold=threshold,
            face_detected_probe=probe_detected,
            face_detected_reference=reference_detected,
        )

    # Stage 5: Matching + geometric verification
    match_count, inlier_count = _match_and_verify(kp1, des1, kp2, des2)

    # Score: ratio of RANSAC inliers to total keypoints
    denominator = max(len(kp1), len(kp2), 1)
    similarity_score = round(float(inlier_count / denominator), 4)

    return FaceVerificationResult(
        verified=similarity_score >= threshold,
        similarity_score=similarity_score,
        threshold=threshold,
        face_detected_probe=probe_detected,
        face_detected_reference=reference_detected,
        match_count=match_count,
        inlier_count=inlier_count,
    )
