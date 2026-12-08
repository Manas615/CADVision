# High-Level System Architecture: CAD-to-Real Position & Dimension Verification

## 1. Overview & Comparison with Presence-Only Triage

The basic pipeline implemented in `cad_verification` classifies component presence (`PRESENT`, `ABSENT`, `UNCERTAIN`) using appearance-invariant registration and multi-cue structural evidence. The advanced geometric verification architecture extends this baseline into **metrology-grade positional and dimensional inspection** in physical units (millimeters).

| Capability | Basic Presence Pipeline (Module 2) | Advanced Geometric Verification (Module 3) |
|---|---|---|
| Alignment | 2D Affine / Homography (Gradient+ECC or SIFT) | Intrinsic undistortion + planar homography or 3D PnP / ICP |
| Part Identity | Projected CAD mask ROI + local search | Instance segmentation + one-to-one Hungarian assignment |
| Occlusion Handling | `UNCERTAIN` for occluded CAD masks or weak cues | Multi-view camera fusion or depth-aware visibility check |
| Measurements | Pixel bounding boxes & heuristic area estimate | Metric centroids, oriented dimensions, and contour areas (mm) |
| Decision Output | `PRESENT` / `ABSENT` / `UNCERTAIN` | Independent Presence + Position Tolerance + Dimension Tolerance (`PASS`/`FAIL`/`REVIEW`) |

---

## 2. Pipeline Components & Data Flow

1. **Image Acquisition & Calibration:**
   - Fixed industrial RGB (or RGB-D / stereo) camera with controlled diffuse illumination and locked exposure/focus.
   - Pre-calibrated camera intrinsics matrix $K$ and radial/tangential distortion coefficients $D$ (`cv2.calibrateCamera`), plus extrinsic pose $[R \mid t]$ relative to a fiducial calibration target or inspection fixture plane.
2. **CAD Preprocessing:**
   - Export multi-view or inspection-pose CAD renders (`FG`), per-part integer stencil masks (`Mask`), nominal part metadata (`JSON`), 3D part centroids $\mathbf{C}^{\text{CAD}}_i \in \mathbb{R}^3$, nominal bounding dimensions $(W^{\text{CAD}}_i, H^{\text{CAD}}_i, D^{\text{CAD}}_i)$ in millimeters, and per-part tolerance bands $(\tau_{\text{pos}}, \tau_{\text{dim}})$.
3. **Real-Image Preprocessing:**
   - Validate image integrity, apply lens undistortion (`cv2.undistort(img, K, D)`), normalize illumination (homomorphic / CLAHE), and suppress sensor/background noise via edge-preserving bilateral filtering.
4. **Part Segmentation (Real Image):**
   - Extract physical part masks and contours using hybrid classical segmentation (adaptive thresholding, Canny/watershed, specular suppression) or a fine-tuned instance segmentation model (e.g., Mask R-CNN / YOLOv8-seg) for low-texture metallic surfaces.
5. **Image Registration:**
   - Select transform family based on scene geometry:
     - **Planar / near-planar parts under small viewpoint shift:** Affine or partial-affine transform (`estimateAffinePartial2D`), or multi-scale Gradient + ECC refinement.
     - **Planar assembly under moderate perspective tilt:** Feature-based **Homography** ($3\times 3$ matrix $H$) via SIFT/SuperPoint + **RANSAC**, rejecting degenerate homographies via determinant bounds, condition number, and spatial spread of inliers.
     - **3D assemblies with significant depth variation (e.g., protruding bolts, recessed inner nuts, multi-tier brackets):** A single 2D homography **fails** because parallax shifts foreground and background planes differently. Use **PnP (`cv2.solvePnPRansac`)** from 2D–3D CAD correspondences or **RGB-D / Stereo 3D point-cloud registration** (coarse FPFH+RANSAC followed by point-to-plane **ICP**) so every part is verified in 3D metric coordinates.
6. **Component Matching:**
   - Associate segmented real instances to projected/registered CAD parts via a cost matrix combining spatial proximity, Hu/Fourier shape descriptors, and appearance embeddings, solved via **Hungarian one-to-one assignment** (`scipy.optimize.linear_sum_assignment`). Ambiguous or many-to-one matches flag `REVIEW`.
7. **Position Verification:**
   - Project/transform the CAD centroid $\mathbf{c}^{\text{CAD}}_i$ into the registered real frame (or lift the real centroid $\mathbf{c}^{\text{real}}_i$ onto the calibrated inspection plane / 3D CAD frame):
     $$\Delta \mathbf{p}_i = \mathbf{c}^{\text{real}}_i - \mathbf{c}^{\text{CAD}}_i, \qquad e_{\text{pos}, i} = \|\Delta \mathbf{p}_i\|_2$$
   - Evaluate `within_tolerance = (e_pos <= tau_pos_mm)` including calibrated uncertainty $\sigma_{\text{pos}}$.
8. **Dimension Verification:**
   - Compare perspective-rectified / metric oriented bounding box (`cv2.minAreaRect`) width $W_i$, height $H_i$, contour area $A_i$, and Hu-moment / circularity shape descriptors against CAD nominals.
   - **Why Pixel Measurements Alone Are Insufficient:** Without knowing camera intrinsics $K$ and object-to-camera distance $Z$ (or a co-planar reference fiducial of known physical size $L_{\text{mm}}$), pixel lengths scale inversely with depth ($s = f / Z$) and vary non-uniformly under perspective foreshortening.
   - **Pixel-to-Millimeter Conversion:**
     - *Planar fixture:* Warp real image onto the calibrated CAD plane via plane homography $H_{\text{plane}}$ derived from a ChArUco/checkerboard target of known square pitch $d_{\text{mm}}$, giving exact uniform scale $\alpha = d_{\text{mm}} / d_{\text{px}}$.
     - *3D / depth-enabled:* Back-project pixels $(u, v)$ with measured depth $Z(u,v)$ via $\mathbf{X}_{\text{mm}} = Z \cdot K^{-1} [u, v, 1]^T$.
9. **Tolerance Checking, Visualization & Report Generation:**
   - Produce annotated CAD/real overlays showing displacement vectors $(\Delta x, \Delta y)$, dimension callouts, color-coded tolerance status, and a versioned JSON inspection report.

---

## 3. Sample Component-Wise Positional & Dimensional Report Schema

```json
{
  "part_name": "Bolts_M8_4",
  "presence_status": "PRESENT",
  "cad_centroid_mm": [48.20, 112.50],
  "real_centroid_mm": [48.42, 112.18],
  "displacement_mm": [0.22, -0.32],
  "positional_error_mm": 0.39,
  "position_tolerance_mm": 1.00,
  "position_within_tolerance": true,
  "cad_dimensions_mm": {"width": 16.00, "height": 16.00, "area": 212.4},
  "real_dimensions_mm": {"width": 16.25, "height": 15.88, "area": 214.1},
  "dimension_error_pct": 1.56,
  "dimension_tolerance_pct": 5.00,
  "dimension_within_tolerance": true
}
```

---

## 4. Suggested Stack, Error Handling & Scalability

- **Technology Stack:** Python 3.11+, OpenCV (calib3d, features2d, imgproc), NumPy/SciPy, Open3D (3D ICP), PyTorch/ONNX Runtime (instance segmentation), FastAPI + Redis/Celery worker queue for high-throughput line inspection, PostgreSQL + S3/MinIO object store for traceable reports and image artifacts, Streamlit for operator review.
- **Error Handling:** Validate file decode, calibration hash freshness, minimum RANSAC inlier count & spatial coverage (convex hull area ratio), homography conditioning, and segmentation confidence; route degraded captures directly to `REVIEW` instead of issuing false `PASS`/`FAIL`.
- **Scalability:** Precompute and cache CAD renders, stencil masks, and descriptors per CAD revision; run preprocessing/segmentation asynchronously on GPU worker nodes; partition inspections by station/camera ID for horizontal scaling.
