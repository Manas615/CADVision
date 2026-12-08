from __future__ import annotations

import cv2
import numpy as np


def extract_components(
    mask: np.ndarray,
    part_map: dict[str, int],
    min_area: int = 120,
    min_dim: int = 6,
) -> list[dict]:
    """Extracts structured per-part CAD mask representations for every JSON part.

    Every JSON-listed part is returned. Parts with zero pixels or thin anti-aliased
    border slivers below thresholds are marked ``visible=False`` so downstream stages
    keep them accounted for as UNCERTAIN rather than falsely reporting ABSENT.
    """
    components: list[dict] = []
    open_kernel = np.ones((3, 3), dtype=np.uint8)

    for name, value in part_map.items():
        raw_binary = (mask == value).astype(np.uint8)
        raw_area = int(raw_binary.sum())

        if raw_area == 0:
            components.append(
                {
                    "name": name,
                    "pixel_value": int(value),
                    "component_index": 0,
                    "visible": False,
                    "raw_area": 0,
                    "area": 0,
                    "bbox": [0, 0, 0, 0],
                    "centroid": [0.0, 0.0],
                    "contours": (),
                    "mask": raw_binary,
                }
            )
            continue

        # Remove 1px anti-aliased edge bleed along neighboring stencil boundaries.
        cleaned = cv2.morphologyEx(raw_binary, cv2.MORPH_OPEN, open_kernel)
        if int(cleaned.sum()) == 0:
            cleaned = raw_binary

        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(cleaned, 8)
        valid_labels = []
        for label in range(1, num_labels):
            _, _, w, h, area = map(int, stats[label])
            if area >= min_area and min(w, h) >= min_dim:
                valid_labels.append(label)

        if not valid_labels:
            # Retain the largest raw connected component for reporting, marked non-visible.
            raw_n, _, raw_stats, raw_centroids = cv2.connectedComponentsWithStats(raw_binary, 8)
            if raw_n > 1:
                best = 1 + int(np.argmax(raw_stats[1:, cv2.CC_STAT_AREA]))
                x, y, w, h, area = map(int, raw_stats[best])
                cx, cy = float(raw_centroids[best][0]), float(raw_centroids[best][1])
            else:
                x, y, w, h, area = 0, 0, 0, 0, raw_area
                cx, cy = 0.0, 0.0
            components.append(
                {
                    "name": name,
                    "pixel_value": int(value),
                    "component_index": 0,
                    "visible": False,
                    "raw_area": raw_area,
                    "area": raw_area,
                    "bbox": [x, y, w, h],
                    "centroid": [cx, cy],
                    "contours": (),
                    "mask": raw_binary * 255,
                }
            )
            continue

        # Combine valid connected components belonging to the same JSON part ID.
        combined_mask = np.isin(labels, valid_labels).astype(np.uint8) * 255
        ys, xs = np.where(combined_mask > 0)
        x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
        total_area = int((combined_mask > 0).sum())
        cx, cy = float(xs.mean()), float(ys.mean())
        contours, _ = cv2.findContours(combined_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        components.append(
            {
                "name": name,
                "pixel_value": int(value),
                "component_index": 0,
                "visible": True,
                "raw_area": raw_area,
                "area": total_area,
                "bbox": [x0, y0, x1 - x0 + 1, y1 - y0 + 1],
                "centroid": [cx, cy],
                "contours": contours,
                "mask": combined_mask,
            }
        )

    return components
