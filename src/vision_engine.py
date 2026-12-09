import os
import tempfile
import cv2
import torch
import numpy as np
from PIL import Image
from ultralytics import YOLO
from lwcc import LWCC


class HybridCrowdEngine:
    def __init__(self, weights_dir="models", upper_thresh=30, lower_thresh=25):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.upper_thresh = upper_thresh
        self.lower_thresh = lower_thresh
        self.use_csrnet = False

        os.makedirs(weights_dir, exist_ok=True)
        yolo_path = os.path.join(weights_dir, "yolov8n.pt")

        # Load pre-trained models
        self.yolo = YOLO(yolo_path)
        self.csrnet = LWCC.load_model(model_name="CSRNet", model_weights="SHA")

    def set_thresholds(self, upper_thresh, lower_thresh):
        self.upper_thresh = upper_thresh
        self.lower_thresh = lower_thresh

    def reset_state(self):
        self.use_csrnet = False

    def _run_csrnet(self, frame_rgb):
        """Runs CSRNet density estimation and returns (count, thermal_overlay)."""
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp_path = tmp.name
            Image.fromarray(frame_rgb).save(tmp_path)

        try:
            density_count, density_map = LWCC.get_count(
                tmp_path, model=self.csrnet, return_density=True
            )
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

        count = max(0, round(float(density_count)))

        # Generate thermal density overlay
        heatmap = (density_map - np.min(density_map)) / (
            np.max(density_map) - np.min(density_map) + 1e-8
        )
        heatmap = cv2.applyColorMap(np.uint8(255 * heatmap), cv2.COLORMAP_JET)
        heatmap = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)
        heatmap = cv2.resize(heatmap, (frame_rgb.shape[1], frame_rgb.shape[0]))
        overlay = cv2.addWeighted(frame_rgb, 0.55, heatmap, 0.45, 0)

        return count, overlay

    def analyze_frame(self, frame_rgb, force_csrnet=False):
        """
        Routes frames between YOLOv8n (sparse) and CSRNet (dense)
        using hysteresis + 0-count dense-crowd fallback.
        """
        if force_csrnet:
            self.use_csrnet = True

        # --- MICRO-SCALE: YOLOv8n (Discrete Object Detection) ---
        if not self.use_csrnet:
            results = self.yolo(
                frame_rgb,
                classes=[0],
                half=(self.device == "cuda"),
                verbose=False
            )[0]
            count = len(results.boxes)
            annotated = results.plot()

            # Fallback: If YOLOv8 sees 0 people, verify with CSRNet in case heads are too tiny/dense
            if count == 0:
                csr_count, csr_overlay = self._run_csrnet(frame_rgb)
                if csr_count >= 15:
                    self.use_csrnet = True
                    return csr_count, csr_overlay, "CSRNet (Density Estimation)"
                return 0, annotated, "YOLOv8n (Object Detection)"

            if count > self.upper_thresh:
                self.use_csrnet = True

            return count, annotated, "YOLOv8n (Object Detection)"

        # --- MACRO-SCALE: CSRNet (Continuous Density Estimation) ---
        count, overlay = self._run_csrnet(frame_rgb)

        if not force_csrnet and count < self.lower_thresh:
            self.use_csrnet = False

        return count, overlay, "CSRNet (Density Estimation)"