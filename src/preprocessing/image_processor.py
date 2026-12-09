"""Document image loading (PNG/JPG/JPEG/PDF) and OpenCV preprocessing pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np
import pypdfium2 as pdfium

from src.config import BLUR_VARIANCE_THRESHOLD


@dataclass
class PreprocessedImage:
    """Container for preprocessed images and computed quality metrics."""

    enhanced_bgr: np.ndarray
    grayscale: np.ndarray
    binary: np.ndarray
    quality_metrics: Dict[str, Any]


def load_document_images(file_path: str | Path) -> List[np.ndarray]:
    """Load an image (PNG/JPG/JPEG) or multi-page PDF into a list of BGR numpy arrays."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        images: List[np.ndarray] = []
        pdf = pdfium.PdfDocument(str(path))
        try:
            for page_idx in range(len(pdf)):
                page = pdf[page_idx]
                page_w = max(1.0, float(page.get_width()))
                # Render around ~1400px width to avoid double-resizing blur
                render_scale = min(3.0, max(1.0, 1400.0 / page_w))
                bitmap = page.render(scale=render_scale)
                pil_img = bitmap.to_pil().convert("RGB")
                bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
                images.append(bgr)
        finally:
            pdf.close()
        return images

    # Use imdecode for full Windows Unicode path compatibility
    raw_bytes = np.fromfile(str(path), dtype=np.uint8)
    img = cv2.imdecode(raw_bytes, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Unable to decode image file: {path}")
    return [img]


def compute_blur_score(gray: np.ndarray) -> float:
    """Compute Laplacian variance on central document region; lower means blurrier."""
    h, w = gray.shape[:2]
    # Focus on central 80% to ignore scanner margins
    cy1, cy2 = int(h * 0.1), int(h * 0.9)
    cx1, cx2 = int(w * 0.1), int(w * 0.9)
    roi = gray[cy1:cy2, cx1:cx2] if (cy2 > cy1 and cx2 > cx1) else gray
    return float(cv2.Laplacian(roi, cv2.CV_64F).var())


def estimate_skew_angle(gray: np.ndarray) -> float:
    """Estimate document skew angle in degrees using Hough line segments on edges."""
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    min_len = max(60, int(min(gray.shape[:2]) * 0.15))
    lines = cv2.HoughLinesP(
        edges,
        rho=1,
        theta=np.pi / 180.0,
        threshold=80,
        minLineLength=min_len,
        maxLineGap=20,
    )

    angles: List[float] = []
    if lines is not None:
        for x1, y1, x2, y2 in np.reshape(lines, (-1, 4)):
            dx = int(x2) - int(x1)
            dy = int(y2) - int(y1)
            if dx == 0 and dy == 0:
                continue
            angle = float(np.degrees(np.arctan2(dy, dx)))
            # Normalize to near-horizontal (-45 to +45) or near-vertical shifted to horizontal
            if -45.0 <= angle <= 45.0:
                angles.append(angle)
            elif 45.0 < angle <= 135.0:
                angles.append(angle - 90.0)
            elif -135.0 <= angle < -45.0:
                angles.append(angle + 90.0)

    if not angles:
        return 0.0

    median_angle = float(np.median(angles))
    # Ignore negligible micro-jitter under 1.0 degree
    if abs(median_angle) < 1.0 or abs(median_angle) > 35.0:
        return 0.0
    return round(median_angle, 2)


def deskew_image(img: np.ndarray, angle_deg: float) -> np.ndarray:
    """Rotate image by -angle_deg around center with white border padding."""
    if abs(angle_deg) < 1.0:
        return img
    h, w = img.shape[:2]
    center = (w / 2.0, h / 2.0)
    rot_mat = cv2.getRotationMatrix2D(center, angle_deg, 1.0)
    cos = abs(rot_mat[0, 0])
    sin = abs(rot_mat[0, 1])
    new_w = int((h * sin) + (w * cos))
    new_h = int((h * cos) + (w * sin))
    rot_mat[0, 2] += (new_w / 2.0) - center[0]
    rot_mat[1, 2] += (new_h / 2.0) - center[1]
    return cv2.warpAffine(
        img,
        rot_mat,
        (new_w, new_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )


def crop_scanner_margins(img: np.ndarray) -> Tuple[np.ndarray, bool]:
    """Crop uniform outer gray scanner padding if present without clipping document content."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Detect regions darker/different from pure outer padding or non-uniform content
    edges = cv2.Canny(gray, 40, 120)
    coords = cv2.findNonZero(edges)
    if coords is None:
        return img, False
    x, y, w, h = cv2.boundingRect(coords)
    orig_h, orig_w = img.shape[:2]
    # Only crop if margins exceed 4% on any side and content stays large
    if w > orig_w * 0.5 and h > orig_h * 0.5 and (w < orig_w * 0.94 or h < orig_h * 0.94):
        pad = 20
        x1 = max(0, x - pad)
        y1 = max(0, y - pad)
        x2 = min(orig_w, x + w + pad)
        y2 = min(orig_h, y + h + pad)
        return img[y1:y2, x1:x2], True
    return img, False


def resize_for_ocr(img: np.ndarray, min_width: int = 1000, max_width: int = 2200) -> np.ndarray:
    """Upscale small images or downscale huge images for optimal OCR legibility."""
    h, w = img.shape[:2]
    if w < min_width:
        scale = min_width / float(w)
        return cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
    if w > max_width:
        scale = max_width / float(w)
        return cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def preprocess_image(img_bgr: np.ndarray) -> PreprocessedImage:
    """Run full preprocessing pipeline: resize, deskew, crop, denoise, CLAHE, threshold."""
    working = resize_for_ocr(img_bgr)
    gray_initial = cv2.cvtColor(working, cv2.COLOR_BGR2GRAY)

    # Measure blur before aggressive sharpening/thresholding
    blur_score = compute_blur_score(gray_initial)
    is_blurry = blur_score < BLUR_VARIANCE_THRESHOLD

    # Estimate & correct skew
    skew_angle = estimate_skew_angle(gray_initial)
    deskew_applied = False
    if abs(skew_angle) >= 1.0:
        working = deskew_image(working, skew_angle)
        deskew_applied = True

    # Crop outer scanner margins after deskew
    working, cropped = crop_scanner_margins(working)

    # Noise reduction (bilateral preserves text edges while smoothing speckle)
    denoised = cv2.bilateralFilter(working, d=5, sigmaColor=40, sigmaSpace=40)

    # Contrast enhancement via CLAHE on L-channel in LAB space
    lab = cv2.cvtColor(denoised, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_ch)
    enhanced_bgr = cv2.cvtColor(cv2.merge((l_enhanced, a_ch, b_ch)), cv2.COLOR_LAB2BGR)

    gray_enhanced = cv2.cvtColor(enhanced_bgr, cv2.COLOR_BGR2GRAY)

    # Adaptive thresholding (useful for Tesseract binary input / contour checks)
    binary = cv2.adaptiveThreshold(
        gray_enhanced,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        12,
    )

    quality_metrics: Dict[str, Any] = {
        "blur_variance": round(blur_score, 2),
        "is_blurry": is_blurry,
        "skew_angle_deg": skew_angle,
        "deskew_applied": deskew_applied,
        "cropped": cropped,
        "processed_width": int(enhanced_bgr.shape[1]),
        "processed_height": int(enhanced_bgr.shape[0]),
        "contrast_std": round(float(np.std(gray_enhanced)), 2),
    }

    return PreprocessedImage(
        enhanced_bgr=enhanced_bgr,
        grayscale=gray_enhanced,
        binary=binary,
        quality_metrics=quality_metrics,
    )
