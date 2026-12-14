from __future__ import annotations

import logging
from typing import Any, TypedDict

from PIL import Image
from .region_config import (
    build_ocr_engine_config,
    build_ocr_engine_config_key,
    resolve_ocr_min_confidence,
)

logger = logging.getLogger(__name__)

try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None  # type: ignore[assignment]

try:
    from paddleocr import PaddleOCR  # type: ignore[import-untyped]
except Exception:  # pragma: no cover
    PaddleOCR = None


Point = tuple[float, float]
Polygon = list[Point]


class OcrLineItem(TypedDict):
    text: str
    confidence: float
    x: float
    y: float
    box: Polygon


class OcrRunner:
    def __init__(self) -> None:
        self._ocr_engines: dict[str, Any] = {}
        self._failed_engine_keys: set[str] = set()
        self._ocr_init_failed = False

    def run(self, image: Image.Image, config: dict[str, Any] | None = None) -> dict[str, Any]:
        logger.info("OCR run started. image_size=%sx%s", image.width, image.height)
        min_confidence = resolve_ocr_min_confidence(config)
        engine_config = build_ocr_engine_config(config)
        logger.info(
            "OCR run config resolved. min_confidence=%.3f engine_config=%s",
            min_confidence,
            engine_config,
        )
        engine = self._get_ocr_engine(engine_config)
        if engine is None or np is None:
            logger.warning("OCR run skipped. engine_available=%s numpy_available=%s", engine is not None, np is not None)
            return {"text": "", "confidence": 0.0, "lines": []}

        try:
            image_rgb = image.convert("RGB")
            image_np = np.asarray(image_rgb)
            prediction = list(engine.predict(image_np))
            logger.info("OCR run step: engine.predict returned. predictions=%s", len(prediction))
        except Exception:
            logger.exception("OCR execution failed")
            return {"text": "", "confidence": 0.0, "lines": []}

        if not prediction:
            logger.info("OCR run finished with empty prediction.")
            return {"text": "", "confidence": 0.0, "lines": []}

        first = prediction[0]
        json_payload = getattr(first, "json", None)
        if not isinstance(json_payload, dict):
            logger.warning("OCR run finished with non-dict payload.")
            return {"text": "", "confidence": 0.0, "lines": []}
        return self._finalize_from_json_payload(json_payload, min_confidence=min_confidence)

    def _finalize_from_json_payload(
        self,
        json_payload: dict[str, Any],
        *,
        min_confidence: float,
    ) -> dict[str, Any]:
        lines_data: list[OcrLineItem] = []
        confidences: list[float] = []

        for poly, text_value, conf_value in self._extract_text_conf_pairs(json_payload):
            if not text_value:
                continue
            if conf_value < min_confidence:
                continue

            # compute a simple center point
            ys = [p[1] for p in poly]
            xs = [p[0] for p in poly]

            lines_data.append({
                "text": text_value,
                "confidence": conf_value,
                "x": sum(xs) / len(xs),
                "y": sum(ys) / len(ys),
                "box": poly,
            })
            confidences.append(conf_value)

        grouped_lines = self._group_by_lines(lines_data)
        final_lines: list[str] = []
        for line in grouped_lines:
            line = sorted(line, key=lambda x: x["x"])
            final_lines.append(" ".join([w["text"] for w in line]))

        combined = "\n".join(final_lines).strip()
        avg_conf = float(sum(confidences) / len(confidences)) if confidences else 0.0
        logger.info(
            "OCR run finished. text_len=%s lines=%s avg_conf=%.3f min_conf=%.3f",
            len(combined),
            len(lines_data),
            avg_conf,
            min_confidence,
        )
        return {"text": combined, "confidence": avg_conf, "lines": lines_data}


    def _group_by_lines(
        self,
        items: list[OcrLineItem],
        y_threshold: float = 12,
    ) -> list[list[OcrLineItem]]:
        # sort top → bottom
        sorted_items = sorted(items, key=lambda x: x["y"])

        lines: list[list[OcrLineItem]] = []
        current_line: list[OcrLineItem] = []

        for item in sorted_items:
            if not current_line:
                current_line.append(item)
                continue

            # compare with last item in current line
            if abs(item["y"] - current_line[-1]["y"]) < y_threshold:
                current_line.append(item)
            else:
                lines.append(current_line)
                current_line = [item]

        if current_line:
            lines.append(current_line)

        return lines

    def _extract_text_conf_pairs(self, result_json: Any) -> list[tuple[Polygon, str, float]]:
        payload_lists = self._extract_ocr_payload_lists(result_json)
        if payload_lists is None:
            return []
        rec_texts, rec_scores, rec_polys = payload_lists

        pairs: list[tuple[Polygon, str, float]] = []
        for text_item, score_item, poly in zip(rec_texts, rec_scores, rec_polys):
            text_value = str(text_item).strip()
            if not text_value:
                continue

            try:
                conf_value = float(score_item)
            except (TypeError, ValueError):
                continue

            normalized_poly = self._normalize_polygon(poly)
            if normalized_poly is None:
                continue
            pairs.append((normalized_poly, text_value, conf_value))
        return pairs

    def _extract_ocr_payload_lists(
        self,
        result_json: Any,
    ) -> tuple[list[Any], list[Any], list[Any]] | None:
        if not isinstance(result_json, dict):
            return None
        payload = result_json.get("res")
        if not isinstance(payload, dict):
            return None

        rec_texts = payload.get("rec_texts")
        rec_scores = payload.get("rec_scores")
        rec_polys = payload.get("rec_polys")
        if not isinstance(rec_texts, list):
            return None
        if not isinstance(rec_scores, list):
            return None
        if not isinstance(rec_polys, list):
            return None
        return rec_texts, rec_scores, rec_polys

    def _normalize_polygon(self, raw_polygon: object) -> Polygon | None:
        if not isinstance(raw_polygon, list):
            return None
        normalized_polygon: Polygon = []
        for point in raw_polygon:
            if not isinstance(point, (list, tuple)) or len(point) < 2:
                return None
            try:
                x = float(point[0])
                y = float(point[1])
            except (TypeError, ValueError):
                return None
            normalized_polygon.append((x, y))
        return normalized_polygon or None

    def _get_ocr_engine(self, config: dict[str, Any]) -> Any:
        if self._ocr_init_failed:
            return None
        if PaddleOCR is None or np is None:
            logger.warning("PaddleOCR or numpy not available. OCR disabled.")
            self._ocr_init_failed = True
            return None

        config_key = build_ocr_engine_config_key(config)
        if config_key in self._ocr_engines:
            return self._ocr_engines[config_key]
        if config_key in self._failed_engine_keys:
            return None

        try:
            engine = PaddleOCR(
                lang="en",
                # PaddleOCR 3.8 otherwise selects v6 for English, changing stored card keys.
                ocr_version="PP-OCRv5",
                device="cpu",
                enable_mkldnn=False,
                paddlex_config=config,
            )
        except Exception:
            logger.exception("Failed to initialize PaddleOCR")
            self._failed_engine_keys.add(config_key)
            return None
        self._ocr_engines[config_key] = engine
        return engine
