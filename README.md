# Graphics and CAD-to-Real-Image Verification System

This project implements an end-to-end visual verification system with three modules:

| Module | Location | Purpose |
|---|---|---|
| 1. Interactive spline and extrusion graphics | [`graphics_module/`](graphics_module/) | Generate Catmull-Rom splines, extrude a 3D ribbon, and display it with texturing through OpenGL |
| 2. CAD-to-real-image part verification | [`cad_verification/`](cad_verification/) | Register CAD and real images, classify components, and generate reports |
| 3. Metrology architecture | [`architecture/`](architecture/) | Describe position and dimension verification in millimeters |

## System Architecture

```mermaid
flowchart TD
    subgraph Graphics["Module 1: Graphics"]
        G1[Control points]
        G2[Catmull-Rom interpolation]
        G3[Parallel-transport frame]
        G4[Ribbon mesh]
        G5[OpenGL viewer]
        G1 --> G2 --> G3 --> G4 --> G5
    end

    subgraph CAD["Module 2: Presence verification"]
        C1[CAD and stencil mask]
        C2[Real photograph]
        C3[Lossless mask decoding]
        C4[Real/CAD registration]
        C5[Multi-cue component matching]
        C6[PRESENT / ABSENT / UNCERTAIN]
        C7[PNG visualizations and JSON reports]
        C1 --> C3 --> C4
        C2 --> C4
        C3 --> C5
        C4 --> C5 --> C6 --> C7
    end

    subgraph Metrology["Module 3: Advanced metrology"]
        M1[Camera calibration]
        M2[PnP / homography / ICP registration]
        M3[Metric position]
        M4[Metric dimensions]
        M5[PASS / FAIL / REVIEW]
        M1 --> M2 --> M3
        M2 --> M4
        M3 --> M5
        M4 --> M5
    end
```

Detailed diagrams and formulas are available in:

- [`architecture/system_architecture.md`](architecture/system_architecture.md)
- [`architecture/architecture_diagram.md`](architecture/architecture_diagram.md)

## Repository Layout

```text
.
|-- graphics_module/
|   |-- include/                 C++ headers
|   |-- src/                     Spline, mesh, shader, texture and viewer sources
|   |-- inputs/                  Example control-point files
|   |-- textures/                Viewer textures
|   `-- README.md
|-- cad_verification/
|   |-- app.py                   Streamlit interface
|   |-- src/                     CV pipeline modules
|   |-- data/                    CAD/real/mask/JSON dataset
|   `-- README.md
|-- architecture/                Metrology architecture and diagrams
|-- tests/                       C++ and Python tests
|-- outputs/
|   |-- graphics/                OpenGL screenshots
|   |-- cad/                     Per-sample visualizations and reports
|   `-- reports/cad_summary.json Consolidated verification summary
|-- build/graphics/              Existing Visual Studio/CMake build
|-- submission.md                Validation report and deliverables summary
`-- README.md
```

---

# Module 1: Catmull-Rom Graphics

The graphics module creates an open or closed Catmull-Rom curve from a text file, generates left/right ribbon vertices using a parallel-transport/Bishop frame, and renders a continuous 3D surface with GLFW, GLAD, GLM, OpenGL 3.3, and `stb_image`.

## Features

- 2D and 3D control-point parsing
- Uniform and centripetal Catmull-Rom interpolation
- Open curves with reflected endpoints
- Closed curves with wrapped control points
- Parallel-transported ribbon extrusion
- Miter clamping for sharp turns
- Consistent triangle winding and surface normals
- Arc-length-based UV coordinates
- Orbit, pan, and zoom camera controls
- Runtime width and sampling-resolution changes
- Wireframe/textured presets
- PNG framebuffer capture

## Prerequisites

- Windows 10 or 11
- Visual Studio 2019 or 2022 with **Desktop development with C++**
- CMake 3.16 or newer
- A GPU and driver supporting OpenGL 3.3 Core

## Build

Open PowerShell at the repository root and run:

```powershell
cmake -S graphics_module -B build/graphics -G "Visual Studio 16 2019" -A x64
cmake --build build/graphics --config Release
```

If Visual Studio 2019 is not installed, use the current Visual Studio generator:

```powershell
cmake -S graphics_module -B build/graphics -G "Visual Studio 17 2022" -A x64
cmake --build build/graphics --config Release
```

The build downloads GLFW and GLM with CMake `FetchContent` when they are not already present.

## Run Interactive Viewer

```powershell
.\build\graphics\Release\spline_extrusion.exe `
  --points ".\graphics_module\inputs\Assignment Points.txt" `
  --texture ".\graphics_module\textures\road_surface.png" `
  --width 0.55 `
  --res 24
```

The interactive window should show:

1. Control points
2. The interpolated Catmull-Rom spline
3. The continuous extruded ribbon
4. Surface normals and arc-length UV-mapped texture when the textured preset is active

The process remains open until **Esc** is pressed or the window is closed.

## Capture Validation Screenshots

```powershell
.\build\graphics\Release\spline_extrusion.exe `
  --points ".\graphics_module\inputs\Assignment Points.txt" `
  --texture ".\graphics_module\textures\road_surface.png" `
  --width 0.55 `
  --res 24 `
  --capture ".\outputs\graphics"
```

The capture mode writes these files:

- `01_control_points.png`
- `02_catmull_rom_spline.png`
- `03_extruded_wireframe.png`
- `04_textured_geometry.png`

Press `F12` during interactive use to save a screenshot manually.

## Example Control-Point Inputs

```powershell
# Open 2D curve
.\build\graphics\Release\spline_extrusion.exe --points ".\graphics_module\inputs\straight_line.txt" --texture ".\graphics_module\textures\checker_grid.jpg"

# Sharp turn
.\build\graphics\Release\spline_extrusion.exe --points ".\graphics_module\inputs\sharp_turn.txt" --texture ".\graphics_module\textures\checker_grid.jpg"

# Closed loop
.\build\graphics\Release\spline_extrusion.exe --points ".\graphics_module\inputs\closed_loop.txt" --texture ".\graphics_module\textures\checker_grid.jpg"

# 3D path
.\build\graphics\Release\spline_extrusion.exe --points ".\graphics_module\inputs\curved_3d.txt" --texture ".\graphics_module\textures\road_surface.png"
```

Supported point syntax is one point per line:

```text
x,y
x,y,z
```

Comma-separated, whitespace-separated, and mixed comma/whitespace forms are accepted.

## Keyboard and Mouse Controls

| Action | Control |
|---|---|
| Control-point view | `1` |
| Spline and control points | `2` |
| Extruded wireframe | `3` |
| Textured extrusion | `4` |
| Increase/decrease ribbon width | `W` / `S` or `Up` / `Down` |
| Increase/decrease sampling resolution | `+` / `-` |
| Open/closed curve | `L` |
| Uniform/centripetal Catmull-Rom | `M` |
| Toggle UV tiling | `U` |
| Toggle wireframe | `F` |
| Toggle texture | `T` |
| Toggle control points | `C` |
| Toggle spline | `P` |
| Reset camera | `R` |
| Save screenshot | `F12` |
| Quit | `Esc` |

| Camera action | Mouse |
|---|---|
| Orbit | Left-drag |
| Pan | Right-drag or `Shift`+left-drag |
| Zoom | Mouse wheel |

## Graphics Output Gallery

| Control points | Catmull-Rom spline |
|---|---|
| ![Control points](outputs/graphics/01_control_points.png) | ![Spline](outputs/graphics/02_catmull_rom_spline.png) |

| Wireframe | Textured geometry |
|---|---|
| ![Wireframe](outputs/graphics/03_extruded_wireframe.png) | ![Textured geometry](outputs/graphics/04_textured_geometry.png) |

Additional validation captures:

- [Closed loop](outputs/graphics/closed_loop/04_textured_geometry.png)
- [Sharp turn](outputs/graphics/sharp_turn/04_textured_geometry.png)
- [Curved 3D path](outputs/graphics/curved_3d/04_textured_geometry.png)
- [Straight line](outputs/graphics/straight_line/04_textured_geometry.png)

---

# Module 2: CAD-to-Real-Image Verification

The Python pipeline discovers supported dataset layouts, loads CAD masks without lossy stencil conversion, registers the CAD to the real photograph, evaluates each component using several visual cues, and exports side-by-side visualizations plus JSON data.

## Supported Dataset Formats

### Folder convention

```text
cad_verification/data/
`-- BG_00/
    |-- FG_00.png
    |-- BG_00.png
    |-- Mask_00_00.bmp
    `-- 0000.json
```

### Prompt convention

```text
*_Real.png
*_CAD.png
*_Mask.png or *_Mask.bmp
*_PartNamesToPixelMap.json
```

The JSON mapping associates integer stencil values with part names. `Mask_*.bmp` values are retained losslessly, including masks whose active stencil channel is red.

## Prerequisites

- Python 3.10 or newer; Python 3.13 is listed in the project documentation
- PowerShell

## Installation

```powershell
cd ".\cad_verification"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Return to the repository root when running the commands below.

## Batch Verification

```powershell
python -m cad_verification.src.report_generator `
  --data ".\cad_verification\data" `
  --out ".\outputs\cad"
```

The CLI discovers all supported samples and creates:

```text
outputs/cad/<sample>/
|-- annotated_cad.png
|-- annotated_real.png
|-- comparison.png
`-- report.json

outputs/reports/cad_summary.json
```

Alternatively, run from inside `cad_verification/`:

```powershell
cd cad_verification
python -m src.report_generator --data data --out ../outputs/cad
```

## Interactive Streamlit UI

```powershell
cd ".\cad_verification"
python -m streamlit run app.py
```

Open the URL printed by Streamlit, usually `http://localhost:8501`.

The UI provides two modes:

1. **Dataset Folder:** scan a folder, select a discovered sample, and run verification.
2. **Upload Files:** upload a real photograph, CAD image, stencil mask, and JSON part mapping.

It also exposes PRESENT and ABSENT thresholds and allows JSON report download.

## Verification Method

1. Validate and decode the real, CAD, mask, and JSON inputs.
2. Preserve the integer stencil ID for every CAD part.
3. Morphologically remove single-pixel anti-aliasing bleed.
4. Register the CAD to the real image using:
   - masked multi-scale gradient correlation,
   - ECC affine refinement, or
   - SIFT + RANSAC homography for textured viewpoint shifts.
5. Evaluate mask boundaries, interior relief, gradient orientation, and local keypoints.
6. Classify each component:
   - `PRESENT`: sufficient visual evidence
   - `ABSENT`: missing structural evidence
   - `UNCERTAIN`: occluded, tiny, weakly registered, or inconclusive

## Status Interpretation

| Status | Meaning |
|---|---|
| `PRESENT` | The component has enough matching evidence |
| `ABSENT` | The component is likely missing |
| `UNCERTAIN` | Evidence is too weak or the CAD component is occluded/slivered |
| `REVIEW_REQUIRED` | No definite absence was found, but uncertain components require review |
| `MISSING_COMPONENTS` | At least one component was classified as absent |

The thresholds are configurable in the Streamlit sidebar. The default values are `PRESENT = 0.52` and `ABSENT = 0.36`.

## CAD Output Gallery

| Comparison | Annotated real image |
|---|---|
| ![CAD comparison](outputs/cad/BG_00/comparison.png) | ![Annotated real image](outputs/cad/BG_00/annotated_real.png) |

Additional samples:

- [BG_00 Test Image](outputs/cad/BG_00_TestImage/comparison.png)
- [BG_00 Test Image 2](outputs/cad/BG_00_TestImage2/comparison.png)
- [BG_00 Test Image 3](outputs/cad/BG_00_TestImage3/comparison.png)
- [TestCase2](outputs/cad/TestCase2__BG_00/comparison.png)

## Validation Summary

The processed dataset contains five sample groups and 32 JSON-listed parts per sample.

| Sample | Overall status | Present | Absent | Uncertain |
|---|---|---:|---:|---:|
| `BG_00` | `REVIEW_REQUIRED` | 14 | 0 | 18 |
| `BG_00_TestImage` | `MISSING_COMPONENTS` | 12 | 2 | 18 |
| `BG_00_TestImage2` | `MISSING_COMPONENTS` | 13 | 1 | 18 |
| `BG_00_TestImage3` | `MISSING_COMPONENTS` | 13 | 1 | 18 |
| `TestCase2/BG_00` | `MISSING_COMPONENTS` | 6 | 2 | 24 |

The consolidated machine-readable summary is [`outputs/reports/cad_summary.json`](outputs/reports/cad_summary.json).

These results were generated by the repository's heuristic visual pipeline. They are qualitative validation results, not a formal accuracy benchmark because the supplied data does not include a ground-truth annotation file.

---

# Module 3: Position and Dimension Architecture

The advanced metrology design extends presence-only verification to calibrated physical measurements:

- camera intrinsics and distortion calibration
- CAD and real-image registration
- planar homography or 3D PnP/ICP registration
- component centroid displacement in millimeters
- measured width, height, area, and shape
- per-part position and dimension tolerances
- `PASS`, `FAIL`, and `REVIEW` decisions

The implementation design and report schema are documented in [`architecture/system_architecture.md`](architecture/system_architecture.md).

For a planar assembly, the architecture uses a known calibration target to convert pixels to millimeters. For depth-enabled or stereo inspection, pixels are back-projected using calibrated depth and camera intrinsics.

## Metric Report Example

```json
{
  "part_name": "Bolts_M8_4",
  "presence_status": "PRESENT",
  "cad_centroid_mm": [48.20, 112.50],
  "real_centroid_mm": [48.42, 112.18],
  "positional_error_mm": 0.39,
  "position_tolerance_mm": 1.00,
  "position_within_tolerance": true,
  "dimension_within_tolerance": true
}
```

---

# Tests

## Graphics unit tests

```powershell
.\build\graphics\Release\test_spline.exe
```

The executable validates point parsing, Catmull-Rom interpolation, closed-loop continuity, straight-line scaling, and sharp-turn miter clamping.

## Python unit tests

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

The tests cover prompt-schema discovery, stencil-mask decoding, absent and occluded components, visualization generation, and JSON report generation.

## Run Both

```powershell
.\build\graphics\Release\test_spline.exe
python -m unittest discover -s tests -p "test_*.py" -v
```

---

# Troubleshooting

## The graphics executable exits immediately

- Run it from a terminal with a working path and no quotes around `Assignment Points.txt` unnecessarily.
- Verify that `road_surface.png` or `checker_grid.jpg` exists.
- Confirm that `graphics_module/inputs/Assignment Points.txt` exists.
- Update or confirm the OpenGL 3.3 graphics driver.
- In a remote/virtual machine session, use `--capture` if no desktop is available.

## CMake cannot find Visual Studio 2019

Use the Visual Studio 2022 generator if you have VS 2022 installed:

```powershell
cmake -S graphics_module -B build/graphics -G "Visual Studio 17 2022" -A x64
```

## Streamlit cannot find modules

Start Streamlit from `cad_verification/` so the local `src` package is available:

```powershell
cd ".\cad_verification"
python -m streamlit run app.py
```

## No dataset samples are discovered

Confirm the data directory contains one of the supported layouts described above and that the JSON and mask files use matching stencil identifiers.

# Submission Summary

See [`submission.md`](submission.md) for the detailed implementation record, validation commands, screenshots, dataset results, and deliverables summary.
