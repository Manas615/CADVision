from __future__ import annotations

import cv2
import numpy as np

STATUS_COLORS = {
    "PRESENT": (50, 205, 50),     # Green (BGR)
    "ABSENT": (45, 45, 235),      # Red (BGR)
    "UNCERTAIN": (0, 215, 255),   # Yellow/Amber (BGR)
}


def short_label(name: str, max_len: int = 24) -> str:
    if len(name) <= max_len:
        return name
    head = max(6, max_len - 10)
    return f"{name[:head]}..{name[-(max_len - head - 2):]}"


def stable_color(index: int) -> tuple[int, int, int]:
    return (
        int((53 * index + 70) % 190 + 50),
        int((97 * index + 80) % 190 + 50),
        int((139 * index + 50) % 190 + 50),
    )


def annotate_cad(sample, components: list[dict]) -> np.ndarray:
    out = sample.cad.copy()
    scale = max(0.5, min(1.4, out.shape[1] / 1800.0))
    thick = max(1, int(round(2 * scale)))

    for idx, comp in enumerate(components):
        if not comp["visible"]:
            continue
        color = stable_color(idx)
        mask_bool = comp["mask"] > 0
        out[mask_bool] = (0.62 * out[mask_bool] + 0.38 * np.array(color)).astype(np.uint8)
        x, y, w, h = comp["bbox"]
        cv2.rectangle(out, (x, y), (x + w, y + h), color, thick)
        label_y = max(int(20 * scale), y - 6)
        cv2.putText(
            out,
            short_label(comp["name"], 26),
            (x, label_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55 * scale,
            color,
            thick,
            cv2.LINE_AA,
        )
    return out


def annotate_real(sample, results: list[dict]) -> np.ndarray:
    out = sample.real.copy()
    scale = max(0.5, min(1.4, out.shape[1] / 1800.0))
    thick = max(2, int(round(2.5 * scale)))

    # Draw registered bounding boxes directly on physical components when available.
    for res in results:
        bbox = res.get("real_bbox")
        if not bbox:
            continue
        x, y, w, h = bbox
        color = STATUS_COLORS[res["status"]]
        cv2.rectangle(out, (x, y), (x + w, y + h), color, thick)
        tag = f'{short_label(res["part_name"], 22)} ({res["confidence"]:.2f})'
        ty = max(int(24 * scale), y - 6)
        cv2.putText(
            out,
            tag,
            (x, ty),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52 * scale,
            (15, 15, 15),
            thick + 2,
            cv2.LINE_AA,
        )
        cv2.putText(
            out,
            tag,
            (x, ty),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52 * scale,
            color,
            max(1, thick - 1),
            cv2.LINE_AA,
        )

    return out


def build_comparison(cad_annotated: np.ndarray, real_annotated: np.ndarray, report: dict) -> np.ndarray:
    target_h = 900
    w1 = int(round(cad_annotated.shape[1] * target_h / cad_annotated.shape[0]))
    w2 = int(round(real_annotated.shape[1] * target_h / real_annotated.shape[0]))
    panel_w = 560

    left = cv2.resize(cad_annotated, (w1, target_h))
    right = cv2.resize(real_annotated, (w2, target_h))

    canvas = np.full((target_h, w1 + w2 + panel_w, 3), (24, 26, 32), dtype=np.uint8)
    canvas[:, :w1] = left
    canvas[:, w1 : w1 + w2] = right

    # Top banners on CAD and Real images.
    cv2.rectangle(canvas, (0, 0), (w1, 36), (18, 20, 24), -1)
    cv2.putText(canvas, "CAD Model + Mask Components", (14, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (235, 235, 240), 2, cv2.LINE_AA)
    cv2.rectangle(canvas, (w1, 0), (w1 + w2, 36), (18, 20, 24), -1)
    cv2.putText(canvas, "Real Photo + Part Verification", (w1 + 14, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (235, 235, 240), 2, cv2.LINE_AA)

    # Verification table panel on the right.
    px = w1 + w2 + 16
    y = 32
    cv2.putText(canvas, f"Sample: {report['sample']}", (px, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (240, 240, 245), 2, cv2.LINE_AA)
    y += 28
    cv2.putText(
        canvas,
        f"Overall: {report['overall_status']}",
        (px, y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.62,
        STATUS_COLORS["PRESENT"] if report["overall_status"] == "ALL_PRESENT" else (
            STATUS_COLORS["ABSENT"] if report["overall_status"] == "MISSING_COMPONENTS" else STATUS_COLORS["UNCERTAIN"]
        ),
        2,
        cv2.LINE_AA,
    )
    y += 28
    summary = (
        f"Total: {report['total_components']}  |  "
        f"Present: {report['detected_components']}  |  "
        f"Absent: {report['absent_components']}  |  "
        f"Uncertain: {report['uncertain_components']}"
    )
    cv2.putText(canvas, summary, (px, y), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (210, 215, 225), 1, cv2.LINE_AA)
    y += 14
    cv2.line(canvas, (px, y), (w1 + w2 + panel_w - 16, y), (70, 75, 88), 1)
    y += 24

    # Sort visible/classified parts first (ABSENT, UNCERTAIN, PRESENT) so critical items show clearly.
    priority = {"ABSENT": 0, "UNCERTAIN": 1, "PRESENT": 2}
    ordered = sorted(
        report["components"],
        key=lambda r: (priority.get(r["status"], 3), 0 if r.get("real_bbox") else 1, -r["confidence"]),
    )
    max_rows = (target_h - y - 16) // 22
    for row in ordered[:max_rows]:
        color = STATUS_COLORS[row["status"]]
        text = f'{short_label(row["part_name"], 28):28s} {row["status"]:9s} {row["confidence"]:.2f}'
        cv2.putText(canvas, text, (px, y), cv2.FONT_HERSHEY_SIMPLEX, 0.44, color, 1, cv2.LINE_AA)
        y += 22

    if len(ordered) > max_rows:
        cv2.putText(
            canvas,
            f"... +{len(ordered) - max_rows} additional JSON entries in report.json",
            (px, target_h - 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (170, 175, 185),
            1,
            cv2.LINE_AA,
        )
    return canvas
