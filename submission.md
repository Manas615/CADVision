# Submission: Graphics Development & CAD-to-Real-Image Part Verification System

## 1. Project Overview

This repository provides a complete, modular solution covering all three components of the assignment:

1. **Module 1 (`graphics_module/`):** C++17 / OpenGL 3.3 Catmull-Rom spline interpolation and continuous 3D ribbon extrusion viewer built with GLFW, GLAD, GLM, and `stb_image`.
2. **Module 2 (`cad_verification/`):** Python 3.13 / OpenCV CAD-to-real-image part verification pipeline and Streamlit review UI.
3. **Module 3 (`architecture/`):** High-level metrology architecture for registered position and dimension verification in physical units (millimeters).

---

## 2. Implemented Features

### Module 1: Catmull-Rom Spline Geometry Extrusion
- **Input Parsing (`src/spline.cpp`):** Reads 2D (`x,y`) and 3D (`x,y,z`) comma- or whitespace-separated control points (tested on `Assignment Points.txt`, `straight_line.txt`, `sharp_turn.txt`, `closed_loop.txt`, and `curved_3d.txt`).
- **Catmull-Rom Mathematics (`include/spline.h`, `src/spline.cpp`):** Implements both Centripetal ($\alpha = 0.5$) and standard Uniform Catmull-Rom polynomial evaluation, analytical/numerical unit tangents, linear reflection endpoint handling for open curves, and index-wrapping for closed loops.
- **Mesh Extrusion (`include/mesh_extruder.h`, `src/mesh_extruder.cpp`):** Builds parallel-transported Bishop frames with miter clamping to prevent bowties and self-overlap on sharp turns, generating left/right vertices, consistent CCW triangle indices, surface normals, and arc-length UV coordinates.
- **OpenGL Rendering & Textures (`src/main.cpp`, `src/shader.cpp`, `src/texture_loader.cpp`):** Loads PNG and JPEG textures via `stb_image.h`, provides interactive orbit/pan/zoom camera controls, runtime width (`W/S`) and resolution (`+/-`) adjustments, open/closed toggle (`L`), wireframe (`F`), textured mode (`T`), presets (`1-4`), and PNG framebuffer capture (`--capture` / `F12`).

### Module 2: CAD-to-Real-Image Part Verification
- **Dataset Discovery & Lossless Mask Loading (`src/dataset_loader.py`):** Dynamically discovers both `FG_00.png / BG_00*.png / Mask_00_00.bmp / 0000.json` and `*_Real.* / *_CAD.* / *_Mask.* / *_PartNamesToPixelMap.json` formats. Preserves exact integer `StencilValue` IDs from single-channel or single-active-channel BGR masks (preventing lossy `BGR2GRAY` collapse of R-channel stencil IDs).
- **CAD Mask Segmentation (`src/mask_processor.py`):** Dynamically extracts connected components, bounding boxes, centroids, and contours for every JSON-listed part, removes 1px anti-aliasing edge bleed via `3x3` morphological opening, and marks occluded (`0 px`) or negligible-area parts as non-visible (`UNCERTAIN` rather than falsely `ABSENT`).
- **Adaptive Registration & Multi-Cue Matching (`src/cad_processor.py`, `src/real_image_processor.py`, `src/feature_matcher.py`, `src/part_detector.py`):** Combines multi-scale masked gradient correlation + ECC affine refinement (and SIFT+RANSAC homography selection) to register CAD to real photographs despite lighting/color/material differences. Evaluates mask-boundary gradient correlation, boundary ring energy, interior relief/contrast, gradient orientation cosine similarity, and ROI-restricted SIFT/ORB correspondences to classify each part as `PRESENT`, `ABSENT`, or `UNCERTAIN`.
- **Visualizations, Reports & UI (`src/visualization.py`, `src/report_generator.py`, `app.py`):** Outputs color-coded real-image bounding boxes (`GREEN` = PRESENT, `RED` = ABSENT, `YELLOW` = UNCERTAIN), annotated CAD masks, side-by-side comparison panels with component tables, `report.json`, and an interactive Streamlit dashboard (`app.py`).

### Module 3: Position & Dimension Verification Architecture
- Detailed pipeline, registration decision logic (Affine vs. Homography+RANSAC vs. PnP/ICP for 3D depth parallax), metric centroid error formulas, pixel-to-millimeter calibration methods, tolerance report schema, error handling, and Mermaid diagrams in [system_architecture.md](file:///c:/Users/manas/Downloads/VIZ/architecture/system_architecture.md) and [architecture_diagram.md](file:///c:/Users/manas/Downloads/VIZ/architecture/architecture_diagram.md).

---

## 3. Build, Test & Execution Commands (Windows PowerShell)

```powershell
# 1. Build & test C++ graphics module
cmake -S graphics_module -B build/graphics -G "Visual Studio 16 2019" -A x64
cmake --build build/graphics --config Release
.\build\graphics\Release\test_spline.exe

# 2. Run interactive OpenGL spline viewer
.\build\graphics\Release\spline_extrusion.exe --points "graphics_module/inputs/Assignment Points.txt" --texture "graphics_module/textures/road_surface.png" --width 0.55 --res 24

# 3. Run Python CV unit tests
python -m unittest discover -s tests -p "test_*.py" -v

# 4. Run batch CAD verification on downloaded dataset
cd cad_verification
python -m src.report_generator --data data --out ../outputs/cad

# 5. Launch Streamlit UI
python -m streamlit run app.py
```

---

## 4. Verification Results & Captured Outputs

### Automated Tests
- **C++ Spline & Extrusion Tests (`test_spline.exe`):** Passed (`All C++ spline & extrusion tests passed.`). Verified exact control-point interpolation (centripetal & uniform), closed-loop seam continuity, straight-line width scaling, sharp-turn miter clamping, 2D/3D file parsing, and invalid-file error handling.
- **Python CV Unit Tests (`tests/test_cad_verification.py`):** 3/3 passed (`Ran 3 tests in 1.356s ... OK`). Verified prompt-schema discovery, R-channel stencil BMP decoding, occluded-part `UNCERTAIN` handling, missing-part `ABSENT` detection, output visualization/JSON generation, and incomplete-group rejection.
- **Streamlit UI Smoke Test:** `app.py` compiled and served HTTP health check (`Streamlit health: ok`).

### Module 1 Screenshots (`outputs/graphics/`)
1. Control points: [01_control_points.png](file:///c:/Users/manas/Downloads/VIZ/outputs/graphics/01_control_points.png)
2. Catmull-Rom spline: [02_catmull_rom_spline.png](file:///c:/Users/manas/Downloads/VIZ/outputs/graphics/02_catmull_rom_spline.png)
3. Extruded wireframe geometry: [03_extruded_wireframe.png](file:///c:/Users/manas/Downloads/VIZ/outputs/graphics/03_extruded_wireframe.png)
4. Textured extruded geometry (PNG): [04_textured_geometry.png](file:///c:/Users/manas/Downloads/VIZ/outputs/graphics/04_textured_geometry.png)
5. Additional validated cases:
   - Closed loop (JPEG checker texture): [closed_loop/04_textured_geometry.png](file:///c:/Users/manas/Downloads/VIZ/outputs/graphics/closed_loop/04_textured_geometry.png)
   - Sharp S-turn: [sharp_turn/04_textured_geometry.png](file:///c:/Users/manas/Downloads/VIZ/outputs/graphics/sharp_turn/04_textured_geometry.png)
   - 3D tilted path: [curved_3d/04_textured_geometry.png](file:///c:/Users/manas/Downloads/VIZ/outputs/graphics/curved_3d/04_textured_geometry.png)
   - Straight line: [straight_line/04_textured_geometry.png](file:///c:/Users/manas/Downloads/VIZ/outputs/graphics/straight_line/04_textured_geometry.png)

### Module 2 Dataset Verification Outputs (`outputs/cad/`)
All 5 samples from the provided Google Drive dataset (`32` JSON-listed parts per sample) were processed end-to-end. Note: the Drive dataset does not include separate ground-truth annotation files, so correctness was verified qualitatively against visual inspection of the CAD and real photographs rather than claiming a formal quantitative benchmark accuracy.

| Sample | Overall Status | Total | Present | Absent | Uncertain | Observed Absent Parts | Report |
|---|---|---:|---:|---:|---:|---|---|
| `BG_00` | `REVIEW_REQUIRED` | 32 | 14 | 0 | 18 (occluded/slivers) | None | [report.json](file:///c:/Users/manas/Downloads/VIZ/outputs/cad/BG_00/report.json) |
| `BG_00_TestImage` | `MISSING_COMPONENTS` | 32 | 12 | 2 | 18 (occluded/slivers) | `large_washer_1`, `hex nut ... 1.021` (top-right bolt+washer missing) | [report.json](file:///c:/Users/manas/Downloads/VIZ/outputs/cad/BG_00_TestImage/report.json) |
| `BG_00_TestImage2` | `MISSING_COMPONENTS` | 32 | 13 | 1 | 18 (occluded/slivers) | `large_washer_1` (top-right bolt halo/tamper) | [report.json](file:///c:/Users/manas/Downloads/VIZ/outputs/cad/BG_00_TestImage2/report.json) |
| `BG_00_TestImage3` | `MISSING_COMPONENTS` | 32 | 13 | 1 | 18 (occluded/slivers) | `hex nut ... 1.017` (top-left bolt head erased) | [report.json](file:///c:/Users/manas/Downloads/VIZ/outputs/cad/BG_00_TestImage3/report.json) |
| `TestCase2/BG_00` | `MISSING_COMPONENTS` | 32 | 6 | 2 | 24 (occluded/slivers) | `Bolts_M8_2`, `Bolts_M8_1` (top two empty plate holes) | [report.json](file:///c:/Users/manas/Downloads/VIZ/outputs/cad/TestCase2__BG_00/report.json) |

Sample comparison visualizations:
- [BG_00/comparison.png](file:///c:/Users/manas/Downloads/VIZ/outputs/cad/BG_00/comparison.png)
- [BG_00_TestImage/comparison.png](file:///c:/Users/manas/Downloads/VIZ/outputs/cad/BG_00_TestImage/comparison.png)
- [BG_00_TestImage3/comparison.png](file:///c:/Users/manas/Downloads/VIZ/outputs/cad/BG_00_TestImage3/comparison.png)
- [TestCase2__BG_00/comparison.png](file:///c:/Users/manas/Downloads/VIZ/outputs/cad/TestCase2__BG_00/comparison.png)
- Consolidated summary: [cad_summary.json](file:///c:/Users/manas/Downloads/VIZ/outputs/reports/cad_summary.json)
