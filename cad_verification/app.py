from __future__ import annotations

from pathlib import Path
import tempfile
import streamlit as st

from src.dataset_loader import discover_samples
from src.report_generator import process_sample

st.set_page_config(page_title="CAD Part Verification", layout="wide")
st.title("CAD-to-Real-Image Part Verification")
st.caption(
    "Registers the CAD model onto the real photograph using multi-scale gradient + ECC / SIFT-RANSAC, "
    "then evaluates boundary correlation, interior relief, orientation alignment, and local keypoints."
)

mode = st.sidebar.radio("Input Source", ["Dataset Folder", "Upload Files"])
present_thresh = st.sidebar.slider("PRESENT threshold", 0.30, 0.85, 0.52, 0.02)
absent_thresh = st.sidebar.slider("ABSENT threshold", 0.10, 0.60, 0.36, 0.02)
if absent_thresh >= present_thresh:
    st.sidebar.warning("ABSENT threshold must be lower than PRESENT threshold.")

out_root = st.sidebar.text_input("Output folder", str(Path(__file__).resolve().parent.parent / "outputs" / "cad"))

if mode == "Dataset Folder":
    data_root = st.text_input("Dataset root", str(Path(__file__).resolve().parent / "data"))
    if st.button("Scan dataset"):
        try:
            samples = discover_samples(data_root)
            if not samples:
                st.error("No matching CAD/Real/Mask/JSON sample groups found.")
            else:
                st.session_state.samples = samples
                st.success(f"Discovered {len(samples)} sample(s).")
        except Exception as exc:
            st.error(str(exc))

    if st.session_state.get("samples"):
        names = [item[0] for item in st.session_state.samples]
        selected = st.selectbox("Select sample", names)
        if st.button("Run verification"):
            paths = next(item for item in st.session_state.samples if item[0] == selected)
            report, folder = process_sample(paths, out_root, present_thresh, absent_thresh)
            st.session_state.report = report
            st.session_state.folder = str(folder)
else:
    c_up1, c_up2 = st.columns(2)
    real_file = c_up1.file_uploader("Real Photograph", type=["png", "jpg", "jpeg"])
    cad_file = c_up2.file_uploader("CAD Image", type=["png", "jpg", "jpeg"])
    mask_file = c_up1.file_uploader("CAD Segmentation Mask", type=["png", "bmp"])
    json_file = c_up2.file_uploader("Part Mapping JSON", type=["json"])

    if st.button("Verify uploaded files"):
        if not (real_file and cad_file and mask_file and json_file):
            st.error("Please upload all four files.")
        else:
            with tempfile.TemporaryDirectory() as tmp:
                tmp_dir = Path(tmp)
                rp = tmp_dir / f"upload_Real{Path(real_file.name).suffix}"
                cp = tmp_dir / f"upload_CAD{Path(cad_file.name).suffix}"
                mp = tmp_dir / f"upload_Mask{Path(mask_file.name).suffix}"
                jp = tmp_dir / "upload_PartNamesToPixelMap.json"
                rp.write_bytes(real_file.getvalue())
                cp.write_bytes(cad_file.getvalue())
                mp.write_bytes(mask_file.getvalue())
                jp.write_bytes(json_file.getvalue())
                report, folder = process_sample(("uploaded_sample", rp, cp, mp, jp), out_root, present_thresh, absent_thresh)
                st.session_state.report = report
                st.session_state.folder = str(folder)

if st.session_state.get("report"):
    report = st.session_state.report
    folder = Path(st.session_state.folder)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total CAD Parts", report["total_components"])
    c2.metric("Present", report["detected_components"])
    c3.metric("Absent", report["absent_components"])
    c4.metric("Uncertain", report["uncertain_components"])
    c5.metric("Time (s)", report["processing_seconds"])

    st.subheader(f"Overall Status: {report['overall_status']}  ({report['registration']['registration_method']}, score={report['registration']['registration_score']})")
    left, right = st.columns(2)
    left.image(str(folder / "annotated_cad.png"), caption="Annotated CAD", use_container_width=True)
    right.image(str(folder / "annotated_real.png"), caption="Annotated Real Photograph", use_container_width=True)
    st.image(str(folder / "comparison.png"), caption="Side-by-Side Comparison & Verification Table", use_container_width=True)
    st.dataframe(report["components"], use_container_width=True)
    st.download_button(
        "Download JSON Report",
        (folder / "report.json").read_bytes(),
        file_name=f"{report['sample'].replace('/', '_')}_report.json",
        mime="application/json",
    )
