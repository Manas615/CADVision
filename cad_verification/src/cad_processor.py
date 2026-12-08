from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np


@dataclass
class CadFeatures:
    gray: np.ndarray
    clahe: np.ndarray
    gx: np.ndarray
    gy: np.ndarray
    grad_mag: np.ndarray
    edges: np.ndarray
    fg_mask: np.ndarray


def compute_gradient_fields(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    smoothed = cv2.GaussianBlur(gray, (5, 5), 1.0)
    gx = cv2.Sobel(smoothed, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(smoothed, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.log1p(cv2.magnitude(gx, gy))
    return gx, gy, mag


def preprocess_cad(cad_bgr: np.ndarray, mask: np.ndarray) -> CadFeatures:
    gray = cv2.cvtColor(cad_bgr, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    gx, gy, grad_mag = compute_gradient_fields(gray)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0.8), 40, 120)

    fg_mask = (mask > 0).astype(np.uint8) * 255
    if int(fg_mask.sum()) == 0:
        fg_mask = (gray > 8).astype(np.uint8) * 255

    return CadFeatures(
        gray=gray,
        clahe=clahe,
        gx=gx,
        gy=gy,
        grad_mag=grad_mag,
        edges=edges,
        fg_mask=fg_mask,
    )
