"""
OCR and Computer Vision Processing Engine.
Handles image preprocessing (denoising, contrast enhancement, deskewing),
PDF page rendering via PyMuPDF (fitz), Tesseract OCR execution, and QR code detection.
"""
import os
import math
import logging
import cv2
import numpy as np
import pytesseract
from PIL import Image
import fitz  # PyMuPDF
from config import Config

logger = logging.getLogger(__name__)

# Configure pytesseract binary path if available
if Config.TESSERACT_CMD and os.path.exists(Config.TESSERACT_CMD):
    pytesseract.pytesseract.tesseract_cmd = Config.TESSERACT_CMD

def preprocess_image_cv(image_np: np.ndarray) -> np.ndarray:
    """
    Apply OpenCV preprocessing: grayscale, noise reduction, deskewing, and adaptive binarization.
    """
    if len(image_np.shape) == 3:
        gray = cv2.cvtColor(image_np, cv2.COLOR_BGR2GRAY)
    else:
        gray = image_np

    # Denoise using bilateral filter to keep edges sharp
    denoised = cv2.bilateralFilter(gray, 9, 75, 75)

    # Detect skew and deskew
    try:
        coords = np.column_stack(np.where(denoised < 200))
        if len(coords) > 100:
            angle = cv2.minAreaRect(coords)[-1]
            if angle < -45:
                angle = -(90 + angle)
            else:
                angle = -angle
            if abs(angle) > 0.5 and abs(angle) < 45:
                (h, w) = denoised.shape[:2]
                center = (w // 2, h // 2)
                M = cv2.getRotationMatrix2D(center, angle, 1.0)
                denoised = cv2.warpAffine(denoised, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    except Exception as e:
        logger.debug("Deskew skipped: %s", e)

    # Adaptive contrast thresholding (Otsu)
    _, thresh = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return thresh

def detect_qr_code(image_np: np.ndarray) -> tuple[bool, str]:
    """Detect and decode QR code in image using OpenCV."""
    try:
        detector = cv2.QRCodeDetector()
        data, bbox, _ = detector.detectAndDecode(image_np)
        if bbox is not None and data:
            return True, data
    except Exception as e:
        logger.debug("QR detection failed: %s", e)
    return False, ""

def extract_text_from_image(image_path: str) -> dict:
    """Run preprocessing, QR detection, and Tesseract OCR on an image file."""
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Image file not found: {image_path}")

    # Read image via OpenCV
    img_bgr = cv2.imread(image_path)
    if img_bgr is None:
        # Fallback to PIL
        pil_img = Image.open(image_path)
        img_bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    has_qr, qr_data = detect_qr_code(img_bgr)
    processed = preprocess_image_cv(img_bgr)

    # Run OCR with pytesseract
    try:
        # Configuration: Automatic Page Segmentation with OSD
        custom_config = r'--oem 3 --psm 3'
        raw_text = pytesseract.image_to_string(processed, config=custom_config)
        # Also compute confidence
        data = pytesseract.image_to_data(processed, output_type=pytesseract.Output.DICT)
        confs = [int(c) for c in data['conf'] if str(c).replace('-1', '').strip() != '']
        avg_conf = (sum(confs) / len(confs)) if confs else 70.0
    except Exception as e:
        logger.warning("Pytesseract failed on image (%s). Falling back to direct extraction.", e)
        raw_text = ""
        avg_conf = 0.0

    return {
        "raw_text": raw_text.strip(),
        "confidence": round(avg_conf, 2),
        "has_qr": has_qr,
        "qr_data": qr_data,
        "page_count": 1,
        "is_pdf": False
    }

def extract_text_from_pdf(pdf_path: str) -> dict:
    """
    Process PDF with PyMuPDF:
    1. Extract embedded digital text
    2. Render pages to high-resolution images for OCR and QR detection
    3. Aggregate the cleanest output
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    doc = fitz.open(pdf_path)
    page_count = len(doc)
    
    digital_text_parts = []
    ocr_text_parts = []
    qr_data_found = ""
    has_qr = False
    confidences = []

    for page_idx in range(min(page_count, 5)):  # Process up to 5 pages
        page = doc[page_idx]
        text = page.get_text("text").strip()
        if text:
            digital_text_parts.append(text)

        # Render page to image at 2.0x scale (144 DPI) for OCR and QR checks
        zoom = 2.0
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        
        # Convert pixmap to numpy array
        img_np = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
        if pix.n == 4:
            img_np = cv2.cvtColor(img_np, cv2.COLOR_RGBA2BGR)
        elif pix.n == 3:
            img_np = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)

        # Check QR
        q_found, q_data = detect_qr_code(img_np)
        if q_found:
            has_qr = True
            qr_data_found = q_data

        # Run OCR if digital text is scarce
        if len(text) < 150:
            processed = preprocess_image_cv(img_np)
            try:
                page_ocr = pytesseract.image_to_string(processed, config=r'--oem 3 --psm 3')
                ocr_text_parts.append(page_ocr)
                data = pytesseract.image_to_data(processed, output_type=pytesseract.Output.DICT)
                confs = [int(c) for c in data['conf'] if str(c).replace('-1', '').strip() != '']
                if confs:
                    confidences.append(sum(confs) / len(confs))
            except Exception as e:
                logger.debug("Tesseract error on PDF page %d: %s", page_idx, e)

    doc.close()

    digital_text = "\n\n".join(digital_text_parts).strip()
    ocr_text = "\n\n".join(ocr_text_parts).strip()

    # Determine best text output
    if len(digital_text) >= 150:
        final_text = digital_text
        confidence = 98.0  # Digital text has near-perfect OCR accuracy
        is_digital = True
    else:
        final_text = (digital_text + "\n" + ocr_text).strip()
        confidence = round(sum(confidences) / len(confidences), 2) if confidences else 75.0
        is_digital = False

    return {
        "raw_text": final_text,
        "confidence": confidence,
        "has_qr": has_qr,
        "qr_data": qr_data_found,
        "page_count": page_count,
        "is_pdf": True,
        "is_digital": is_digital
    }

def process_document(file_path: str) -> dict:
    """Universal dispatcher for PDF and image OCR processing."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in [".png", ".jpg", ".jpeg"]:
        return extract_text_from_image(file_path)
    else:
        raise ValueError(f"Unsupported file format: {ext}")
