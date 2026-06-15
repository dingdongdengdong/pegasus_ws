#!/usr/bin/env python3
"""
FastAPI inference server for Pegasus crane defect detection.

The API loads YOLO weights at startup and accepts drone camera images for
single-image or batch inference.
"""

from __future__ import annotations

import json
import os
import re
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from ultralytics import YOLO

DEFECT_CLASSES = ["crack", "corrosion", "paint_damage"]
MODEL_PATH = os.getenv("PEGASUS_YOLO_MODEL", "yolov8m.pt")
RUNS_DIR = Path(os.getenv("PEGASUS_API_RUNS_DIR", "runs/api"))
MAX_IMAGE_BYTES = int(os.getenv("PEGASUS_API_MAX_IMAGE_BYTES", str(20 * 1024 * 1024)))
MAX_BATCH_IMAGES = int(os.getenv("PEGASUS_API_MAX_BATCH_IMAGES", "16"))

STARTED_AT = time.monotonic()


def utc_timestamp() -> str:
    """Return a filesystem-safe UTC timestamp."""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def safe_filename(filename: str | None, fallback: str = "image.jpg") -> str:
    """Normalize untrusted upload names before writing them under runs/api."""
    name = Path(filename or fallback).name
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return name or fallback


def load_yolo_model(model_path: str = MODEL_PATH) -> YOLO:
    """Load YOLO weights. Kept separate for test monkeypatching."""
    return YOLO(model_path)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model = None
    app.state.model_path = MODEL_PATH
    app.state.model_error = None
    app.state.model_loaded_at = None
    try:
        app.state.model = load_yolo_model(MODEL_PATH)
        app.state.model_loaded_at = datetime.now(timezone.utc).isoformat()
    except Exception as exc:  # pragma: no cover - exercised by health behavior in production
        app.state.model_error = str(exc)
    yield


app = FastAPI(
    title="Pegasus Crane Defect Detection API",
    version="0.1.0",
    description="YOLO inference API for crack, corrosion, and paint damage detection.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)},
    )


async def read_image_upload(file: UploadFile) -> tuple[bytes, np.ndarray]:
    """Validate and decode an uploaded image into an OpenCV BGR array."""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="Upload must be an image file")

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image is empty")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded image exceeds size limit")

    encoded = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid image")

    return image_bytes, image


def format_detections(result: Any, model: Any) -> list[dict[str, Any]]:
    """Convert Ultralytics result boxes to the public JSON schema."""
    boxes = getattr(result, "boxes", None)
    if boxes is None or len(boxes) == 0:
        return []

    xyxy = boxes.xyxy.cpu().numpy()
    confidences = boxes.conf.cpu().numpy()
    class_ids = boxes.cls.cpu().numpy().astype(int)
    names = getattr(result, "names", None) or getattr(model, "names", None) or {}

    detections: list[dict[str, Any]] = []
    for bbox, confidence, class_id in zip(xyxy, confidences, class_ids):
        class_name = class_name_for_id(names, int(class_id))
        detections.append(
            {
                "class": class_name,
                "confidence": round(float(confidence), 6),
                "bbox": [round(float(coord), 3) for coord in bbox.tolist()],
            }
        )
    return detections


def class_name_for_id(names: Any, class_id: int) -> str:
    if isinstance(names, dict):
        return names.get(class_id, fallback_class_name(class_id))
    if isinstance(names, (list, tuple)) and class_id < len(names):
        return str(names[class_id])
    return fallback_class_name(class_id)


def fallback_class_name(class_id: int) -> str:
    if class_id < len(DEFECT_CLASSES):
        return DEFECT_CLASSES[class_id]
    return f"class_{class_id}"


def predict_image(image: np.ndarray) -> tuple[list[dict[str, Any]], float]:
    """Run model inference and return detections plus latency in milliseconds."""
    model = app.state.model
    if model is None:
        raise HTTPException(status_code=503, detail=f"Model unavailable: {app.state.model_error}")

    started = time.perf_counter()
    results = model(image)
    elapsed_ms = (time.perf_counter() - started) * 1000
    result = results[0] if isinstance(results, list) else results
    return format_detections(result, model), elapsed_ms


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True))


def save_single_result(image_bytes: bytes, filename: str, payload: dict[str, Any]) -> Path:
    run_dir = RUNS_DIR / utc_timestamp()
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / safe_filename(filename)).write_bytes(image_bytes)
    write_json(run_dir / "result.json", payload)
    return run_dir


def save_batch_result(results: list[dict[str, Any]]) -> Path:
    run_dir = RUNS_DIR / utc_timestamp()
    run_dir.mkdir(parents=True, exist_ok=True)
    for idx, item in enumerate(results):
        image_bytes = item.pop("_image_bytes")
        filename = safe_filename(item["filename"], fallback=f"image_{idx}.jpg")
        (run_dir / f"{idx:03d}_{filename}").write_bytes(image_bytes)
    write_json(run_dir / "batch_result.json", {"results": results})
    return run_dir


@app.get("/health")
async def health() -> dict[str, Any]:
    model_loaded = app.state.model is not None
    return {
        "status": "ok" if model_loaded else "degraded",
        "model_loaded": model_loaded,
        "model_path": app.state.model_path,
        "model_error": app.state.model_error,
        "model_loaded_at": app.state.model_loaded_at,
        "uptime_seconds": round(time.monotonic() - STARTED_AT, 3),
    }


@app.post("/predict")
async def predict(file: UploadFile = File(...)) -> dict[str, Any]:
    image_bytes, image = await read_image_upload(file)
    detections, inference_ms = predict_image(image)
    payload = {
        "filename": file.filename,
        "detections": detections,
        "count": len(detections),
        "inference_ms": round(inference_ms, 3),
    }
    run_dir = save_single_result(image_bytes, file.filename or "image.jpg", payload)
    payload["saved_to"] = str(run_dir)
    return payload


@app.post("/batch-predict")
async def batch_predict(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    if not files:
        raise HTTPException(status_code=400, detail="At least one image is required")
    if len(files) > MAX_BATCH_IMAGES:
        raise HTTPException(status_code=413, detail=f"Batch limit is {MAX_BATCH_IMAGES} images")

    results: list[dict[str, Any]] = []
    for file in files:
        image_bytes, image = await read_image_upload(file)
        detections, inference_ms = predict_image(image)
        results.append(
            {
                "filename": file.filename,
                "detections": detections,
                "count": len(detections),
                "inference_ms": round(inference_ms, 3),
                "_image_bytes": image_bytes,
            }
        )

    run_dir = save_batch_result(results)
    return {
        "results": results,
        "count": len(results),
        "saved_to": str(run_dir),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("scripts.api_server:app", host="0.0.0.0", port=8000, reload=False)
