from __future__ import annotations

import cv2
import numpy as np

from .cad_processor import compute_gradient_fields, preprocess_cad
from .feature_matcher import evaluate_registered_part, match_local_sift
from .real_image_processor import preprocess_real_image, register_cad_to_real


def verify_parts(
    sample,
    components: list[dict],
    present_threshold: float = 0.52,
    absent_threshold: float = 0.36,
) -> tuple[list[dict], dict]:
    """Verifies every JSON-listed CAD component against the real photograph."""
    cad_features = preprocess_cad(sample.cad, sample.mask)
    real_proc = preprocess_real_image(sample.real)
    reg = register_cad_to_real(cad_features, real_proc)

    proc_scale = min(1.0, 1600.0 / float(max(sample.real.shape[:2])))
    total_fg_area = max(1, sum(c["area"] for c in components if c["visible"]))

    results: list[dict] = []

    if reg.homography_3x3 is None or reg.score < 0.12:
        # Global registration failed: fall back to conservative local SIFT/ORB triage.
        for comp in components:
            if not comp["visible"]:
                results.append(
                    {
                        "part_name": comp["name"],
                        "cad_pixel_value": comp["pixel_value"],
                        "status": "UNCERTAIN",
                        "confidence": 0.0,
                        "cad_area": comp["area"],
                        "matched_area": None,
                        "cad_bbox": comp["bbox"],
                        "real_bbox": None,
                        "matches": 0,
                        "inliers": 0,
                        "reason": "Occluded or insufficient visible CAD mask area in this view",
                    }
                )
                continue

            sift_ev = match_local_sift(cad_features.clahe, real_proc["clahe"], comp["mask"])
            inliers = sift_ev["inliers"]
            ratio = sift_ev["inlier_ratio"]
            conf = float(np.clip((1.0 - np.exp(-inliers / 10.0)) * min(ratio / 0.65, 1.0), 0.0, 1.0))
            if conf >= present_threshold and inliers >= 5:
                status = "PRESENT"
                reason = "Matched via local SIFT/RANSAC fallback"
            else:
                status = "UNCERTAIN"
                reason = "Global registration unreliable; cannot rule out occlusion or viewpoint shift"
            results.append(
                {
                    "part_name": comp["name"],
                    "cad_pixel_value": comp["pixel_value"],
                    "status": status,
                    "confidence": round(conf, 4),
                    "cad_area": comp["area"],
                    "matched_area": None,
                    "cad_bbox": comp["bbox"],
                    "real_bbox": None,
                    "matches": sift_ev["matches"],
                    "inliers": inliers,
                    "reason": reason,
                }
            )
        return results, {
            "registration_method": reg.method,
            "registration_score": round(reg.score, 4),
            "sift_inliers": reg.sift_inliers,
            "homography": None,
        }

    # Warp CAD and mask into scaled real-image processing frame.
    rw = max(1, int(round(sample.real.shape[1] * proc_scale)))
    rh = max(1, int(round(sample.real.shape[0] * proc_scale)))
    S_real = np.diag([proc_scale, proc_scale, 1.0])
    H_cad_to_proc = S_real @ reg.homography_3x3.astype(np.float64)

    warped_cad = cv2.warpPerspective(sample.cad, H_cad_to_proc, (rw, rh))
    warped_cad_gray = cv2.cvtColor(warped_cad, cv2.COLOR_BGR2GRAY)
    warped_fg = cv2.warpPerspective(
        cad_features.fg_mask, H_cad_to_proc, (rw, rh), flags=cv2.INTER_NEAREST
    )

    real_sm_gray = cv2.resize(real_proc["gray"], (rw, rh))
    real_sm_clahe = cv2.resize(real_proc["clahe"], (rw, rh))
    rgx, rgy, rmag = compute_gradient_fields(real_sm_gray)
    cgx, cgy, cmag = compute_gradient_fields(warped_cad_gray)

    fg_vals = rmag[warped_fg > 0]
    edge_vals = fg_vals[fg_vals > 1.2]
    edge_ref = float(np.percentile(edge_vals, 90)) if edge_vals.size > 50 else 3.6
    edge_ref = max(edge_ref, 3.0)

    for comp in components:
        if not comp["visible"]:
            results.append(
                {
                    "part_name": comp["name"],
                    "cad_pixel_value": comp["pixel_value"],
                    "status": "UNCERTAIN",
                    "confidence": 0.0,
                    "cad_area": comp["area"],
                    "matched_area": None,
                    "cad_bbox": comp["bbox"],
                    "real_bbox": None,
                    "matches": 0,
                    "inliers": 0,
                    "reason": "Occluded or negligible visible area in CAD mask view",
                }
            )
            continue

        warped_part_mask = cv2.warpPerspective(
            comp["mask"], H_cad_to_proc, (rw, rh), flags=cv2.INTER_NEAREST
        )
        ev = evaluate_registered_part(
            warped_cad_gray=warped_cad_gray,
            warped_part_mask=warped_part_mask,
            real_gray=real_sm_gray,
            real_clahe=real_sm_clahe,
            real_gx=rgx,
            real_gy=rgy,
            real_grad_mag=rmag,
            cad_gx=cgx,
            cad_gy=cgy,
            cad_grad_mag=cmag,
            edge_ref=edge_ref,
        )
        if not ev["valid"]:
            results.append(
                {
                    "part_name": comp["name"],
                    "cad_pixel_value": comp["pixel_value"],
                    "status": "UNCERTAIN",
                    "confidence": 0.0,
                    "cad_area": comp["area"],
                    "matched_area": None,
                    "cad_bbox": comp["bbox"],
                    "real_bbox": None,
                    "matches": 0,
                    "inliers": 0,
                    "reason": "Projected ROI fell outside real-image bounds",
                }
            )
            continue

        is_large_plate = comp["area"] > 0.12 * total_fg_area
        ring_ratio = float(min(1.0, ev["ring_mag"] / edge_ref))
        int_ratio = float(min(1.0, ev["int_mag"] / (edge_ref * 0.90)))
        std_score = float(min(1.0, ev["int_std"] / 28.0))
        struct_score = float(min(1.0, ev["struct_ncc"] / 0.28))
        ori_score = float(min(1.0, ev["ori_cos"] / 0.42))
        sift_score = float(min(1.0, ev["inliers"] / 5.0))

        if is_large_plate:
            conf = 0.45 * struct_score + 0.35 * ring_ratio + 0.20 * ori_score
        else:
            boundary_score = 0.55 * struct_score + 0.45 * ring_ratio
            interior_score = 0.65 * int_ratio + 0.35 * std_score
            feature_score = max(ori_score, sift_score)
            conf = 0.44 * boundary_score + 0.36 * interior_score + 0.20 * feature_score

            # Physically missing part painted smoothly over a surface has near-zero interior energy.
            if int_ratio < 0.15 and ring_ratio < 0.35:
                conf = min(conf, 0.20)
            # Empty hole / missing fastener: low boundary NCC + weak boundary and interior strength.
            elif (ev["edge_ncc"] < 0.14 and ring_ratio < 0.72 and int_ratio < 0.72) or (
                ev["struct_ncc"] < 0.16 and ring_ratio < 0.72
            ):
                conf = min(conf, absent_threshold - 0.03)
            # Corrupted/erased bolt head or halo distortion: drop to UNCERTAIN or ABSENT.
            elif ev["edge_ncc"] < 0.18 and int_ratio < 0.66 and ring_ratio < 0.80:
                conf = min(conf, absent_threshold - 0.03)
            elif ev["edge_ncc"] < 0.13 and ring_ratio < 0.85 and int_ratio < 0.80:
                conf = min(conf, present_threshold - 0.04)

        conf = float(np.clip(conf, 0.0, 1.0))

        if conf >= present_threshold:
            status = "PRESENT"
            reason = "Consistent boundary gradient, interior relief, and orientation evidence"
        elif conf < absent_threshold:
            status = "ABSENT"
            reason = "Missing boundary/interior structural evidence at registered CAD location"
        else:
            status = "UNCERTAIN"
            reason = "Partial or ambiguous structural evidence (possible occlusion, glare, or damage)"

        bx, by, bw, bh = ev["real_bbox_proc"]
        real_bbox = [
            int(round(bx / proc_scale)),
            int(round(by / proc_scale)),
            int(round(bw / proc_scale)),
            int(round(bh / proc_scale)),
        ]
        matched_area = (
            int(round(comp["area"] * max(0.35, min(1.35, ev["matched_ratio"] + 0.35))))
            if status == "PRESENT"
            else None
        )

        results.append(
            {
                "part_name": comp["name"],
                "cad_pixel_value": comp["pixel_value"],
                "status": status,
                "confidence": round(conf, 4),
                "cad_area": comp["area"],
                "matched_area": matched_area,
                "cad_bbox": comp["bbox"],
                "real_bbox": real_bbox,
                "edge_ncc": round(ev["edge_ncc"], 4),
                "ring_mag": round(ev["ring_mag"], 3),
                "int_mag": round(ev["int_mag"], 3),
                "ori_cos": round(ev["ori_cos"], 4),
                "matches": ev["matches"],
                "inliers": ev["inliers"],
                "reason": reason,
            }
        )

    reg_info = {
        "registration_method": reg.method,
        "registration_score": round(reg.score, 4),
        "sift_inliers": reg.sift_inliers,
        "homography": reg.homography_3x3.tolist(),
    }
    return results, reg_info
