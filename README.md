# Graphics Development and CAD-to-Real-Image Part Verification System

This repository implements both assignment modules plus the advanced geometric verification architecture:

1. **`graphics_module/` (Module 1):** C++17 / OpenGL 3.3 Catmull-Rom spline generation and continuous 3D extruded ribbon mesh viewer using GLFW, GLAD, GLM, and `stb_image`.
2. **`cad_verification/` (Module 2):** Python 3.13 / OpenCV CAD-to-real-image component verification pipeline and Streamlit UI supporting both `FG/BG/Mask/0000.json` and `*_Real/*_CAD/*_Mask/*_PartNamesToPixelMap.json` datasets.
3. **`architecture/` (Module 3):** High-level system architecture and Mermaid diagrams for calibrated position and dimension verification in physical units (mm).
4. **`tests/`:** Automated C++ unit tests (`test_spline.cpp`) and Python pipeline unit tests (`test_cad_verification.py`).
5. **`outputs/`:** Captured OpenGL validation screenshots (`outputs/graphics/`) and actual dataset verification outputs & JSON reports (`outputs/cad/`).

## Quick Start (Windows PowerShell)

### Module 1: Graphics (C++17 / OpenGL)

```powershell
cmake -S graphics_module -B build/graphics -G "Visual Studio 16 2019" -A x64
cmake --build build/graphics --config Release
.\build\graphics\Release\test_spline.exe
.\build\graphics\Release\spline_extrusion.exe --points "graphics_module/inputs/Assignment Points.txt" --texture "graphics_module/textures/road_surface.png" --width 0.55 --res 24
```

### Module 2: CAD Verification (Python / OpenCV / Streamlit)

```powershell
cd cad_verification
python -m pip install -r requirements.txt
python -m src.report_generator --data data --out ../outputs/cad
python -m streamlit run app.py
```

### Automated Tests

```powershell
.\build\graphics\Release\test_spline.exe
python -m unittest discover -s tests -p "test_*.py" -v
```

See [submission.md](file:///c:/Users/manas/Downloads/VIZ/submission.md) for detailed validation results, screenshots, and deliverables summary.
