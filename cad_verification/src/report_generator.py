from __future__ import annotations

import json
from pathlib import Path
import time
import cv2

from .dataset_loader import discover_samples, load_sample
from .mask_processor import extract_components
from .part_detector import verify_parts
from .visualization import annotate_cad, annotate_real, build_comparison


def process_sample(
    paths: tuple[str, Path, Path, Path, Path],
    output_dir: str | Path,
    present_threshold: float = 0.52,
    absent_threshold: float = 0.36,
) -> tuple[dict, Path]:
    started = time.perf_counter()
    sample = load_sample(paths)
    components = extract_components(sample.mask, sample.part_map)
    results, reg_info = verify_parts(
        sample,
        components,
        present_threshold=present_threshold,
        absent_threshold=absent_threshold,
    )

    counts = {
        status: sum(1 for r in results if r["status"] == status)
        for status in ("PRESENT", "ABSENT", "UNCERTAIN")
    }
    elapsed = time.perf_counter() - started

    if counts["ABSENT"] > 0:
        overall = "MISSING_COMPONENTS"
    elif counts["UNCERTAIN"] > 0:
        overall = "REVIEW_REQUIRED"
    else:
        overall = "ALL_PRESENT"

    report = {
        "sample": sample.key,
        "overall_status": overall,
        "total_components": len(results),
        "detected_components": counts["PRESENT"],
        "absent_components": counts["ABSENT"],
        "uncertain_components": counts["UNCERTAIN"],
        "processing_seconds": round(elapsed, 4),
        "thresholds": {
            "present_threshold": present_threshold,
            "absent_threshold": absent_threshold,
        },
        "registration": reg_info,
        "confidence_note": (
            "Heuristic multi-cue structural + feature evidence score, not a calibrated probability."
        ),
        "components": results,
    }

    safe_key = sample.key.replace("/", "__").replace("\\", "__")
    out_folder = Path(output_dir) / safe_key
    out_folder.mkdir(parents=True, exist_ok=True)

    cad_vis = annotate_cad(sample, components)
    real_vis = annotate_real(sample, results)
    comp_vis = build_comparison(cad_vis, real_vis, report)

    cv2.imwrite(str(out_folder / "annotated_cad.png"), cad_vis)
    cv2.imwrite(str(out_folder / "annotated_real.png"), real_vis)
    cv2.imwrite(str(out_folder / "comparison.png"), comp_vis)
    (out_folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report, out_folder


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run CAD-to-Real Part Verification on dataset samples.")
    parser.add_argument("--data", default="data", help="Dataset root folder")
    parser.add_argument("--out", default="../outputs/cad", help="Output folder")
    parser.add_argument("--present", type=float, default=0.52, help="PRESENT confidence threshold")
    parser.add_argument("--absent", type=float, default=0.36, help="ABSENT confidence threshold")
    args = parser.parse_args()

    found = discover_samples(args.data)
    if not found:
        raise SystemExit(f"No samples found under {args.data}")

    for item in found:
        rep, folder = process_sample(item, args.out, args.present, args.absent)
        print(
            f"[{rep['sample']}] {rep['overall_status']} | "
            f"total={rep['total_components']} present={rep['detected_components']} "
            f"absent={rep['absent_components']} uncertain={rep['uncertain_components']} "
            f"time={rep['processing_seconds']}s -> {folder}"
        )
