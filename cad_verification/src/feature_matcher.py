from __future__ import annotations

import cv2
import numpy as np

from .cad_processor import compute_gradient_fields


def match_local_sift(
    cad_gray: np.ndarray,
    real_gray: np.ndarray,
    component_mask: np.ndarray,
) -> dict:
    """Computes SIFT (or ORB fallback) correspondences + RANSAC inliers for a masked ROI."""
    if hasattr(cv2, "SIFT_create"):
        detector = cv2.SIFT_create(nfeatures=1200)
        norm = cv2.NORM_L2
    else:
        detector = cv2.ORB_create(nfeatures=1800, scaleFactor=1.2, nlevels=8)
        norm = cv2.NORM_HAMMING

    kp1, d1 = detector.detectAndCompute(cad_gray, component_mask)
    kp2, d2 = detector.detectAndCompute(real_gray, None)
    if d1 is None or d2 is None or len(d1) < 2 or len(d2) < 2:
        return {
            "matches": 0,
            "inliers": 0,
            "inlier_ratio": 0.0,
            "homography": None,
            "cad_keypoints": len(kp1),
            "real_keypoints": len(kp2),
        }

    pairs = cv2.BFMatcher(norm).knnMatch(d1, d2, k=2)
    good = [
        pair[0]
        for pair in pairs
        if len(pair) == 2 and pair[0].distance < 0.75 * pair[1].distance
    ]
    inliers = 0
    homography = None
    if len(good) >= 4:
        src = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
        dst = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
        homography, mask = cv2.findHomography(src, dst, cv2.RANSAC, 4.0)
        if mask is not None:
            inliers = int(mask.sum())

    return {
        "matches": len(good),
        "inliers": inliers,
        "inlier_ratio": float(inliers / max(len(good), 1)),
        "homography": homography,
        "cad_keypoints": len(kp1),
        "real_keypoints": len(kp2),
    }


def evaluate_registered_part(
    warped_cad_gray: np.ndarray,
    warped_part_mask: np.ndarray,
    real_gray: np.ndarray,
    real_clahe: np.ndarray,
    real_gx: np.ndarray,
    real_gy: np.ndarray,
    real_grad_mag: np.ndarray,
    cad_gx: np.ndarray,
    cad_gy: np.ndarray,
    cad_grad_mag: np.ndarray,
    edge_ref: float,
) -> dict:
    """Computes multi-cue structural + local feature evidence at a registered part ROI."""
    ys, xs = np.where(warped_part_mask > 0)
    if len(xs) == 0:
        return {"valid": False}

    h_img, w_img = real_grad_mag.shape[:2]
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    pad_b = 4
    bx0, by0 = max(0, x0 - pad_b), max(0, y0 - pad_b)
    bx1, by1 = min(w_img, x1 + pad_b + 1), min(h_img, y1 + pad_b + 1)
    bw, bh = bx1 - bx0, by1 - by0
    if bw < 6 or bh < 6:
        return {"valid": False}

    sub_mask = (warped_part_mask[by0:by1, bx0:bx1] > 0).astype(np.uint8)
    ring = cv2.dilate(sub_mask, np.ones((7, 7), np.uint8)) - cv2.erode(
        sub_mask, np.ones((5, 5), np.uint8)
    )
    ring_blur = cv2.GaussianBlur(ring.astype(np.float32), (5, 5), 1.0)
    support = cv2.dilate(sub_mask, np.ones((15, 15), np.uint8)).astype(np.float32)

    margin = max(12, min(20, int(0.15 * max(bw, bh))))
    sx0, sy0 = max(0, bx0 - margin), max(0, by0 - margin)
    sx1, sy1 = min(w_img, bx1 + margin), min(h_img, by1 + margin)
    search_mag = real_grad_mag[sy0:sy1, sx0:sx1]

    edge_ncc = 0.0
    cad_grad_ncc = 0.0
    dx, dy = 0, 0
    if search_mag.shape[0] > bh and search_mag.shape[1] > bw:
        res_ring = cv2.matchTemplate(search_mag, ring_blur, cv2.TM_CCOEFF_NORMED, mask=support)
        res_ring = np.nan_to_num(res_ring, nan=0.0, posinf=0.0, neginf=0.0)
        _, max_ring, _, loc_ring = cv2.minMaxLoc(res_ring)
        edge_ncc = float(max(0.0, max_ring))

        cad_patch = cad_grad_mag[by0:by1, bx0:bx1]
        res_cad = cv2.matchTemplate(search_mag, cad_patch, cv2.TM_CCOEFF_NORMED, mask=support)
        res_cad = np.nan_to_num(res_cad, nan=0.0, posinf=0.0, neginf=0.0)
        _, max_cad, _, loc_cad = cv2.minMaxLoc(res_cad)
        cad_grad_ncc = float(max(0.0, max_cad))

        best_loc = loc_ring if edge_ncc >= cad_grad_ncc else loc_cad
        dx = (sx0 + best_loc[0]) - bx0
        dy = (sy0 + best_loc[1]) - by0

    nx0 = max(0, min(w_img - bw, bx0 + dx))
    ny0 = max(0, min(h_img - bh, by0 + dy))

    real_roi_mag = real_grad_mag[ny0 : ny0 + bh, nx0 : nx0 + bw]
    real_roi_clahe = real_clahe[ny0 : ny0 + bh, nx0 : nx0 + bw]
    real_roi_gray = real_gray[ny0 : ny0 + bh, nx0 : nx0 + bw]
    cad_roi_gray = warped_cad_gray[by0:by1, bx0:bx1]

    m_bool = sub_mask > 0
    m_erode = cv2.erode(sub_mask, np.ones((7, 7), np.uint8)) > 0
    interior_selector = m_erode if m_erode.any() else m_bool

    ring_mag = float(real_roi_mag[ring > 0].mean()) if (ring > 0).any() else 0.0
    int_mag = float(real_roi_mag[interior_selector].mean()) if interior_selector.any() else 0.0
    int_std = float(real_roi_clahe[interior_selector].std()) if interior_selector.any() else 0.0

    # Orientation cosine similarity (invariant to brightness polarity).
    rgx_v = real_gx[ny0 : ny0 + bh, nx0 : nx0 + bw][m_bool]
    rgy_v = real_gy[ny0 : ny0 + bh, nx0 : nx0 + bw][m_bool]
    cgx_v = cad_gx[by0:by1, bx0:bx1][m_bool]
    cgy_v = cad_gy[by0:by1, bx0:bx1][m_bool]
    denom = float(
        np.sqrt(np.sum(cgx_v ** 2 + cgy_v ** 2) * np.sum(rgx_v ** 2 + rgy_v ** 2)) + 1e-6
    )
    ori_cos = float(np.sum(np.abs(cgx_v * rgx_v + cgy_v * rgy_v)) / denom)

    # Local SIFT/ORB check restricted to the registered ROI + margin.
    roi_mask_u8 = (cv2.dilate(sub_mask, np.ones((7, 7), np.uint8)) * 255).astype(np.uint8)
    sift_res = match_local_sift(cad_roi_gray, real_roi_gray, roi_mask_u8)

    # Estimate matched physical region area inside ROI via adaptive gradient activity.
    active_thresh = max(0.35 * edge_ref, 1.0)
    active_mask = (real_roi_mag > active_thresh) & (cv2.dilate(sub_mask, np.ones((3, 3), np.uint8)) > 0)
    matched_ratio = float(active_mask.sum()) / float(max(1, int(m_bool.sum())))

    return {
        "valid": True,
        "real_bbox_proc": [nx0, ny0, bw, bh],
        "shift_proc": [int(dx), int(dy)],
        "edge_ncc": edge_ncc,
        "cad_grad_ncc": cad_grad_ncc,
        "struct_ncc": max(edge_ncc, cad_grad_ncc),
        "ring_mag": ring_mag,
        "int_mag": int_mag,
        "int_std": int_std,
        "ori_cos": ori_cos,
        "matches": sift_res["matches"],
        "inliers": sift_res["inliers"],
        "inlier_ratio": sift_res["inlier_ratio"],
        "cad_keypoints": sift_res["cad_keypoints"],
        "real_keypoints": sift_res["real_keypoints"],
        "matched_ratio": matched_ratio,
    }
