from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import cv2
import numpy as np


@dataclass
class Sample:
    key: str
    real_path: Path
    cad_path: Path
    mask_path: Path
    mapping_path: Path
    real: np.ndarray
    cad: np.ndarray
    mask: np.ndarray
    part_map: dict[str, int]


def _read_mask_preserving_ids(mask_path: Path) -> np.ndarray | None:
    """Reads a segmentation mask without destroying integer stencil IDs."""
    raw = cv2.imread(str(mask_path), cv2.IMREAD_UNCHANGED)
    if raw is None:
        return None
    if raw.ndim == 2:
        return raw.astype(np.int32)
    if raw.ndim == 3:
        # Many CAD renderers encode StencilValue in a single BGR channel (commonly R, index 2).
        b, g, r = raw[:, :, 0], raw[:, :, 1], raw[:, :, 2]
        if np.array_equal(b, g) and np.array_equal(g, r):
            return r.astype(np.int32)
        if b.max() == 0 and g.max() == 0 and r.max() > 0:
            return r.astype(np.int32)
        if g.max() == 0 and r.max() == 0 and b.max() > 0:
            return b.astype(np.int32)
        if b.max() == 0 and r.max() == 0 and g.max() > 0:
            return g.astype(np.int32)
        # Fallback: pack 24-bit RGB channels deterministically so distinct colors stay distinct.
        return (
            (r.astype(np.int32) << 16)
            | (g.astype(np.int32) << 8)
            | b.astype(np.int32)
        )
    raise ValueError(f"Unsupported mask dimensions {raw.shape} in {mask_path}")


def _parse_part_map(mapping_path: Path) -> dict[str, int]:
    try:
        raw = json.loads(mapping_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid part map JSON {mapping_path}: {exc}") from exc

    if not isinstance(raw, dict) or not raw:
        raise ValueError(f"Part map must be a non-empty JSON object: {mapping_path}")

    # Format A: {"Mask_00_00.bmp": [{"NodeId": 0, "Name": "box", "StencilValue": 2}, ...]}
    if len(raw) == 1 and isinstance(next(iter(raw.values())), list):
        entries = next(iter(raw.values()))
        part_map: dict[str, int] = {}
        for idx, item in enumerate(entries):
            if not isinstance(item, dict) or "Name" not in item or "StencilValue" not in item:
                raise ValueError(f"Invalid stencil entry at index {idx} in {mapping_path}")
            name = str(item["Name"])
            if name in part_map:
                name = f"{name}#{idx}"
            part_map[name] = int(item["StencilValue"])
        if not part_map:
            raise ValueError(f"No part entries found in {mapping_path}")
        return part_map

    # Format B: {"Part_A": 100, ...} or {"Part_A": {"pixel_value": 100}, ...}
    part_map = {}
    for name, value in raw.items():
        if isinstance(value, dict):
            value = value.get("pixel_value", value.get("StencilValue", value.get("value", value.get("pixel"))))
        try:
            part_map[str(name)] = int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid pixel value for part {name!r} in {mapping_path}") from exc
    return part_map


def _find_first_existing(folder: Path, patterns: list[str]) -> Path | None:
    for pattern in patterns:
        matches = sorted(folder.glob(pattern))
        if matches:
            return matches[0]
    return None


def discover_samples(root: str | Path) -> list[tuple[str, Path, Path, Path, Path]]:
    """Discovers both *_Real/*_CAD/*_Mask/*_PartNamesToPixelMap.json and FG/BG/Mask/0000.json groups."""
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(f"Dataset directory does not exist: {root}")

    samples: list[tuple[str, Path, Path, Path, Path]] = []
    seen_real: set[Path] = set()

    # Pattern 1: Prompt naming convention (*_Real.jpeg / *_CAD.png / *_Mask.png / *_PartNamesToPixelMap.json)
    for real_ext in ("*.jpeg", "*.jpg", "*.png"):
        for real in sorted(root.rglob(f"*_Real{real_ext[1:]}")):
            stem = real.name.rsplit("_Real.", 1)[0]
            cad = _find_first_existing(real.parent, [f"{stem}_CAD.png", f"{stem}_CAD.jpeg", f"{stem}_CAD.jpg"])
            mask = _find_first_existing(real.parent, [f"{stem}_Mask.png", f"{stem}_Mask.bmp", f"{stem}_Mask.jpg"])
            mapping = real.parent / f"{stem}_PartNamesToPixelMap.json"
            if cad and mask and mapping.is_file():
                rel_prefix = real.parent.relative_to(root).as_posix()
                key = stem if rel_prefix == "." else f"{rel_prefix}/{stem}"
                samples.append((key, real, cad, mask, mapping))
                seen_real.add(real.resolve())

    # Pattern 2: Dataset folder convention (FG_*.png + BG_*.png + Mask_*.bmp + *.json)
    for folder in sorted({p.parent for p in root.rglob("*.json")}):
        cad = _find_first_existing(folder, ["FG_*.png", "FG_*.jpeg", "FG_*.jpg"])
        mask = _find_first_existing(folder, ["Mask_*.bmp", "Mask_*.png"])
        mapping = _find_first_existing(folder, ["0000.json", "*.json"])
        if not (cad and mask and mapping):
            continue
        if mapping.name.endswith("_PartNamesToPixelMap.json"):
            continue

        bg_files = sorted(
            list(folder.glob("BG_*.png"))
            + list(folder.glob("BG_*.jpeg"))
            + list(folder.glob("BG_*.jpg"))
        )
        rel_dir = folder.relative_to(root).as_posix()
        for real in bg_files:
            if real.resolve() in seen_real:
                continue
            key = real.stem if rel_dir == "." else f"{rel_dir}/{real.stem}"
            samples.append((key, real, cad, mask, mapping))
            seen_real.add(real.resolve())

    return samples


def load_sample(paths: tuple[str, Path, Path, Path, Path]) -> Sample:
    key, real_path, cad_path, mask_path, mapping_path = paths
    real = cv2.imread(str(real_path), cv2.IMREAD_COLOR)
    cad = cv2.imread(str(cad_path), cv2.IMREAD_COLOR)
    mask = _read_mask_preserving_ids(mask_path)

    if real is None or real.size == 0:
        raise ValueError(f"Unreadable real image for sample {key}: {real_path}")
    if cad is None or cad.size == 0:
        raise ValueError(f"Unreadable CAD image for sample {key}: {cad_path}")
    if mask is None or mask.size == 0:
        raise ValueError(f"Unreadable mask image for sample {key}: {mask_path}")
    if mask.shape[:2] != cad.shape[:2]:
        # Resize mask with nearest-neighbor only if CAD and mask dimensions differ.
        mask = cv2.resize(
            mask.astype(np.int32),
            (cad.shape[1], cad.shape[0]),
            interpolation=cv2.INTER_NEAREST,
        )

    part_map = _parse_part_map(mapping_path)
    return Sample(key, real_path, cad_path, mask_path, mapping_path, real, cad, mask, part_map)
