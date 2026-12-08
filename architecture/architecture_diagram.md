# System Architecture Diagrams

## End-to-End Verification Pipeline

```mermaid
flowchart LR
  A["Image Acquisition & Calibration (K, D, Fixture Pose)"] --> B["Real Image Validation, Undistortion & Denoising"]
  C["CAD Model, Stencil Mask & Part Metadata (mm)"] --> D["CAD Feature, Boundary & Nominal Geometry Extraction"]
  B --> E["Real Part Segmentation & Edge/Feature Extraction"]
  D --> F["Registration Selection: Affine / Homography+RANSAC / PnP / 3D ICP"]
  E --> F
  F --> G["One-to-One Component Association (Hungarian)"]
  G --> H["Presence Verification (PRESENT / ABSENT / UNCERTAIN)"]
  G --> I["Position Verification (Centroid Displacement & Error in mm)"]
  G --> J["Dimension Verification (Perspective-Corrected W, H, Area & Shape)"]
  H --> K["Tolerance Engine & Uncertainty Gate (PASS / FAIL / REVIEW)"]
  I --> K
  J --> K
  K --> L["Annotated Overlays, Versioned JSON Report & Review UI"]
```

## Registration Strategy Decision Flow

```mermaid
flowchart TD
  R0["Input: CAD + Real Capture"] --> R1{"Known 3D Depth / Stereo or Large Parallax?"}
  R1 -- Yes --> R2["2D-3D PnP (solvePnPRansac) or Depth Point-Cloud ICP"]
  R1 -- No --> R3{"Textured Surface with Distinct SIFT/ORB Matches?"}
  R3 -- Yes --> R4["SIFT + RANSAC Homography (Validate det & Inlier Spread)"]
  R3 -- No --> R5["Multi-Scale Masked Gradient Correlation + ECC Affine Refinement"]
  R2 --> R6{"Quality Checks Passed?"}
  R4 --> R6
  R5 --> R6
  R6 -- Yes --> R7["Proceed to Metric Position & Dimension Inspection"]
  R6 -- No --> R8["Flag Registration Unreliable -> Route to UNCERTAIN / REVIEW"]
```
