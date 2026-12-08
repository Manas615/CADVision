from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np

from .cad_processor import CadFeatures, compute_gradient_fields


@dataclass
class RegistrationResult:
    transform_2x3: np.ndarray | None
    homography_3x3: np.ndarray | None
    method: str
    score: float
    sift_inliers: int


def preprocess_real_image(real_bgr: np.ndarray) -> dict[str, np.ndarray]:
    gray = cv2.cvtColor(real_bgr, cv2.COLOR_BGR2GRAY)
    denoised = cv2.bilateralFilter(gray, d=5, sigmaColor=35, sigmaSpace=35)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(denoised)
    gx, gy, grad_mag = compute_gradient_fields(gray)
    edges = cv2.Canny(denoised, 50, 140)
    return {
        "gray": gray,
        "denoised": denoised,
        "clahe": clahe,
        "gx": gx,
        "gy": gy,
        "grad_mag": grad_mag,
        "edges": edges,
    }


def _try_gradient_ecc_registration(
    cad_features: CadFeatures,
    real_gray: np.ndarray,
    work_dim: float = 720.0,
) -> RegistrationResult:
    s_cad = work_dim / float(max(cad_features.gray.shape[:2]))
    s_real = work_dim / float(max(real_gray.shape[:2]))

    c_sm = cv2.resize(cad_features.gray, None, fx=s_cad, fy=s_cad)
    r_sm = cv2.resize(real_gray, None, fx=s_real, fy=s_real)
    m_sm = cv2.resize(cad_features.fg_mask, None, fx=s_cad, fy=s_cad, interpolation=cv2.INTER_NEAREST)

    _, _, cg = compute_gradient_fields(c_sm)
    _, _, rg = compute_gradient_fields(r_sm)
    cg_n = cv2.normalize(cg, None, 0.0, 1.0, cv2.NORM_MINMAX)
    rg_n = cv2.normalize(rg, None, 0.0, 1.0, cv2.NORM_MINMAX)

    m_dil = cv2.dilate((m_sm > 0).astype(np.uint8), np.ones((7, 7), np.uint8))
    ys, xs = np.where(m_dil > 0)
    if len(xs) < 16:
        return RegistrationResult(None, None, "gradient_ecc", 0.0, 0)

    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    tmpl = cg_n[y0 : y1 + 1, x0 : x1 + 1]
    tmask = m_dil[y0 : y1 + 1, x0 : x1 + 1].astype(np.float32)

    best_score = -1.0
    best_scale = 1.0
    best_loc = (0, 0)
    for scale in np.linspace(0.85, 1.18, 15):
        tw = max(16, int(tmpl.shape[1] * scale))
        th = max(16, int(tmpl.shape[0] * scale))
        if tw >= rg_n.shape[1] or th >= rg_n.shape[0]:
            continue
        t_rs = cv2.resize(tmpl, (tw, th))
        m_rs = cv2.resize(tmask, (tw, th), interpolation=cv2.INTER_NEAREST)
        res = cv2.matchTemplate(rg_n, t_rs, cv2.TM_CCOEFF_NORMED, mask=m_rs)
        res = np.nan_to_num(res, nan=-1.0, posinf=-1.0, neginf=-1.0)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val > best_score:
            best_score = float(max_val)
            best_scale = float(scale)
            best_loc = max_loc

    if best_score < 0.10:
        return RegistrationResult(None, None, "gradient_ecc", max(0.0, best_score), 0)

    warp = np.array(
        [
            [best_scale, 0.0, float(best_loc[0]) - best_scale * float(x0)],
            [0.0, best_scale, float(best_loc[1]) - best_scale * float(y0)],
        ],
        dtype=np.float32,
    )
    final_score = best_score

    try:
        criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-4)
        cc, warp_ecc = cv2.findTransformECC(
            cg_n,
            rg_n,
            warp.copy(),
            cv2.MOTION_AFFINE,
            criteria,
            inputMask=(m_dil * 255).astype(np.uint8),
        )
        det = float(warp_ecc[0, 0] * warp_ecc[1, 1] - warp_ecc[0, 1] * warp_ecc[1, 0])
        if cc > best_score and 0.5 <= det <= 1.8:
            warp = warp_ecc
            final_score = float(cc)
    except cv2.error:
        pass

    s_cad_mat = np.diag([s_cad, s_cad, 1.0])
    s_real_inv = np.diag([1.0 / s_real, 1.0 / s_real, 1.0])
    homog_sm = np.vstack([warp, [0.0, 0.0, 1.0]])
    homog_full = s_real_inv @ homog_sm @ s_cad_mat
    return RegistrationResult(
        transform_2x3=homog_full[:2, :].astype(np.float32),
        homography_3x3=homog_full.astype(np.float32),
        method="gradient_ecc",
        score=float(np.clip(final_score, 0.0, 1.0)),
        sift_inliers=0,
    )


def _try_sift_registration(
    cad_features: CadFeatures,
    real_clahe: np.ndarray,
    work_dim: float = 1024.0,
) -> RegistrationResult:
    if hasattr(cv2, "SIFT_create"):
        detector = cv2.SIFT_create(nfeatures=2500)
        norm = cv2.NORM_L2
    else:
        detector = cv2.ORB_create(nfeatures=3000)
        norm = cv2.NORM_HAMMING

    s_cad = work_dim / float(max(cad_features.clahe.shape[:2]))
    s_real = work_dim / float(max(real_clahe.shape[:2]))
    c_sm = cv2.resize(cad_features.clahe, None, fx=s_cad, fy=s_cad)
    r_sm = cv2.resize(real_clahe, None, fx=s_real, fy=s_real)
    m_sm = cv2.resize(cad_features.fg_mask, None, fx=s_cad, fy=s_cad, interpolation=cv2.INTER_NEAREST)
    m_dil = cv2.dilate(m_sm, np.ones((15, 15), np.uint8))

    kp1, d1 = detector.detectAndCompute(c_sm, m_dil)
    kp2, d2 = detector.detectAndCompute(r_sm, None)
    if d1 is None or d2 is None or len(d1) < 4 or len(d2) < 4:
        return RegistrationResult(None, None, "sift_ransac", 0.0, 0)

    pairs = cv2.BFMatcher(norm).knnMatch(d1, d2, k=2)
    good = [pair[0] for pair in pairs if len(pair) == 2 and pair[0].distance < 0.75 * pair[1].distance]
    if len(good) < 8:
        return RegistrationResult(None, None, "sift_ransac", 0.0, 0)

    src = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    H, inlier_mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
    if H is None or inlier_mask is None:
        return RegistrationResult(None, None, "sift_ransac", 0.0, 0)

    inliers = int(inlier_mask.sum())
    det = float(np.linalg.det(H[:2, :2]))
    if inliers < 8 or not (0.25 <= det <= 4.0):
        return RegistrationResult(None, None, "sift_ransac", 0.0, inliers)

    s_cad_mat = np.diag([s_cad, s_cad, 1.0])
    s_real_inv = np.diag([1.0 / s_real, 1.0 / s_real, 1.0])
    H_full = s_real_inv @ H @ s_cad_mat
    score = float(np.clip(inliers / 40.0, 0.0, 1.0))
    return RegistrationResult(
        transform_2x3=H_full[:2, :].astype(np.float32),
        homography_3x3=H_full.astype(np.float32),
        method="sift_ransac",
        score=score,
        sift_inliers=inliers,
    )


def register_cad_to_real(
    cad_features: CadFeatures,
    real_processed: dict[str, np.ndarray],
) -> RegistrationResult:
    """Selects the best CAD-to-real registration between gradient+ECC and SIFT+RANSAC."""
    grad_reg = _try_gradient_ecc_registration(cad_features, real_processed["gray"])
    sift_reg = _try_sift_registration(cad_features, real_processed["clahe"])

    if sift_reg.homography_3x3 is not None and sift_reg.sift_inliers >= 20 and sift_reg.score > grad_reg.score:
        return sift_reg
    if grad_reg.homography_3x3 is not None:
        return grad_reg
    return sift_reg
