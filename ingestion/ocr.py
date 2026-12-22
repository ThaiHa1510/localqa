"""Offline OCR for horizontal, high-contrast receipt lines."""
from functools import lru_cache
from importlib.util import find_spec
from pathlib import Path


@lru_cache(maxsize=1)
def model():
    import onnxruntime as ort
    ort.disable_telemetry_events()
    package = find_spec("rapidocr")
    if not package:
        raise RuntimeError("Thiếu rapidocr. Cài processor-requirements.txt.")
    path = Path(package.origin).parent / "models/PP-OCRv6_rec_small.onnx"
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
    chars = [""] + session.get_modelmeta().custom_metadata_map["character"].splitlines() + [" "]
    if len(chars) != session.get_outputs()[0].shape[-1]:
        raise RuntimeError("Bộ ký tự OCR không khớp.")
    return session, chars


def lines(image):
    import numpy as np
    from PIL import Image, ImageOps
    if image.width * image.height > 20_000_000:
        raise ValueError("Ảnh quá 20 megapixel.")
    image = ImageOps.exif_transpose(image).convert("RGB")
    ink = np.asarray(image.convert("L")) < 180
    rows = np.flatnonzero(ink.any(axis=1))
    if not len(rows):
        raise ValueError("Ảnh trống.")
    bands = np.split(rows, np.flatnonzero(np.diff(rows) > max(6, image.height // 260)) + 1)
    if len(bands) > 300:
        raise ValueError("Quá nhiều dòng OCR.")
    session, chars = model()
    result = []
    for band in bands:
        if len(band) < 3:
            continue
        cols = np.flatnonzero(ink[band[0]:band[-1]+1].any(axis=0))
        pad = max(2, len(band) // 10)
        crop = image.crop((max(0, int(cols[0])-pad), max(0, int(band[0])-pad),
                           min(image.width, int(cols[-1])+pad+1), min(image.height, int(band[-1])+pad+1)))
        width = min(1600, max(8, round(48 * crop.width / crop.height)))
        pixels = np.asarray(crop.resize((width, 48), Image.Resampling.BILINEAR), dtype=np.float32)
        batch = np.zeros((1, 3, 48, max(320, width)), dtype=np.float32)
        batch[0, :, :, :width] = pixels[:, :, ::-1].transpose(2, 0, 1) / 127.5 - 1
        scores = session.run(None, {session.get_inputs()[0].name: batch})[0][0]
        ids = scores.argmax(axis=1)
        # CTC collapse repeated labels, then drop the blank label (0).
        keep = (ids != 0) & np.r_[True, ids[1:] != ids[:-1]]
        text = "".join(chars[i] for i in ids[keep]).strip()
        if text:
            result.append((text, round(float(scores.max(axis=1)[keep].mean()), 4)))
    if not result:
        raise ValueError("Không nhận dạng được chữ. Hãy kiểm tra ảnh gốc.")
    return result
