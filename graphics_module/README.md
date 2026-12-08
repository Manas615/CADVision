# Catmull-Rom Spline Extrusion (`graphics_module`)

Interactive C++17 / OpenGL 3.3 viewer that generates continuous 3D extruded geometry along a Catmull-Rom spline.

## Features

- **Modular C++ Architecture:**
  - `include/spline.h`, `src/spline.cpp`: 2D/3D point parsing, uniform & centripetal Catmull-Rom interpolation, analytical/numerical tangent evaluation, open (reflected endpoint) and closed (wrapped) curves.
  - `include/mesh_extruder.h`, `src/mesh_extruder.cpp`: Parallel-transported perpendicular vectors with miter clamping, left/right vertices, consistent CCW triangle indices, surface normals, and arc-length UV coordinates.
  - `include/texture_loader.h`, `src/texture_loader.cpp`: PNG and JPEG decoding via `stb_image.h` and framebuffer PNG capture via `stb_image_write.h`.
  - `include/shader.h`, `src/shader.cpp`, `shaders/ribbon.vert`, `shaders/ribbon.frag`: GLSL 330 core shader compilation and directional shading.
  - `third_party/glad`: Offline-generated OpenGL 3.3 Core GLAD loader.

## Build (Windows, MSVC / Visual Studio Build Tools + CMake)

From the repository root:

```powershell
cmake -S graphics_module -B build/graphics -G "Visual Studio 16 2019" -A x64
cmake --build build/graphics --config Release
```

## Run Tests

```powershell
.\build\graphics\Release\test_spline.exe
```

## Run Application

Interactive viewer with `Assignment Points.txt` and a PNG or JPEG texture:

```powershell
.\build\graphics\Release\spline_extrusion.exe --points "graphics_module/inputs/Assignment Points.txt" --texture "graphics_module/textures/road_surface.png" --width 0.55 --res 24
```

Headless/automated validation capture (saves `01_control_points.png`, `02_catmull_rom_spline.png`, `03_extruded_wireframe.png`, `04_textured_geometry.png`):

```powershell
.\build\graphics\Release\spline_extrusion.exe --points "graphics_module/inputs/Assignment Points.txt" --texture "graphics_module/textures/road_surface.png" --width 0.55 --res 24 --capture "outputs/graphics"
```

## Controls

- **Mouse:** Left-drag = orbit, Right-drag (or Shift+Left-drag) = pan, Scroll = zoom
- **Presets:** `1` control points | `2` spline + points | `3` wireframe extrusion | `4` textured extrusion
- **Parameters:** `W/S` or `Up/Down` = extrusion width | `+/-` = sampling resolution | `L` = open/closed curve | `M` = centripetal/uniform | `U` = UV tiling mode
- **Display:** `F` = toggle wireframe | `T` = toggle texture | `C` = toggle control points | `P` = toggle spline curve | `R` = reset view | `F12` = save screenshot | `Esc` = quit
