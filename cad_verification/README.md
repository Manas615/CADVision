# CAD-to-Real-Image Part Verification (`cad_verification`)

Computer vision pipeline and Streamlit UI for verifying whether CAD assembly components are physically present in real-world photographs.

## Supported Dataset Formats

1. **Prompt convention:** `*_Real.jpeg/.jpg/.png`, `*_CAD.png/.jpeg`, `*_Mask.png/.bmp`, `*_PartNamesToPixelMap.json`.
2. **Dataset folder convention:** `FG_*.png` (CAD render), `BG_*.png/.jpeg` (real photo(s)), `Mask_*.bmp/.png` (integer stencil IDs preserved across RGB/R-channel without lossy grayscale conversion), and `0000.json` (`StencilValue` / `Name` records).

All part names and stencil/pixel IDs are parsed dynamically from JSON.

## Architecture & Modules

- `src/dataset_loader.py`: Automatic sample discovery, file/dimension validation, lossless stencil mask decoding, and multi-format JSON parsing.
- `src/mask_processor.py`: Morphological cleaning (`3x3` opening against 1px anti-aliasing bleed), connected components, bounding boxes, centroids, contours, and visibility flagging for occluded parts.
- `src/cad_processor.py`: CAD grayscale, CLAHE, Sobel gradient fields, Canny edges, and foreground mask extraction.
- `src/real_image_processor.py`: Bilateral denoising, CLAHE contrast normalization, and hybrid CAD-to-real global registration (multi-scale masked gradient template matching + ECC affine refinement, with SIFT+RANSAC homography selection when textured viewpoint shifts occur).
- `src/feature_matcher.py`: Bounded local ROI search, mask-boundary edge correlation, CAD-gradient correlation, gradient orientation cosine similarity, interior relief/contrast metrics, and ROI-restricted SIFT/ORB matching.
- `src/part_detector.py`: Tri-state classification (`PRESENT`, `ABSENT`, `UNCERTAIN`) with configurable thresholds and explicit occlusion handling.
- `src/visualization.py`: Annotated CAD overlay, color-coded real-photo boxes (`GREEN`=PRESENT, `RED`=ABSENT, `YELLOW`=UNCERTAIN), and side-by-side comparison + summary table.
- `src/report_generator.py`: Batch CLI runner and JSON report export.
- `app.py`: Streamlit review app with dataset scanning, sample selection, file upload, threshold sliders, visualizations, and JSON download.

## Installation & Execution (Windows PowerShell)

```powershell
cd cad_verification
python -m pip install -r requirements.txt
```

Run batch CLI verification on the dataset:

```powershell
python -m src.report_generator --data data --out ../outputs/cad
```

Launch interactive Streamlit UI:

```powershell
python -m streamlit run app.py
```

Run automated tests from repository root:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```
