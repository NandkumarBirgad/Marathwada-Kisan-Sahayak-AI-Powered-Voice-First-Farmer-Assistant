"""Basic leaf image validation helper before visual disease analysis."""

import json
from pathlib import Path
import sys

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def check_image(image_path: Path) -> dict:
    if not image_path.exists():
        return {"ok": False, "reason": "फाईल सापडली नाही."}
    if image_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return {"ok": False, "reason": f"अवैध फॉरमॅट. वापरा: {sorted(ALLOWED_EXTENSIONS)}"}
    if image_path.stat().st_size < 5 * 1024:
        return {"ok": False, "reason": "फोटो खूप लहान आहे. स्पष्ट फोटो पुन्हा अपलोड करा."}

    info = {
        "ok": True,
        "file": image_path.name,
        "size_kb": round(image_path.stat().st_size / 1024, 1),
        "note": "फोटोवरून एकट्याने रोग निश्चित घोषित केला जात नाही.",
    }
    try:
        from PIL import Image, ImageStat

        with Image.open(image_path) as img:
            w, h = img.size
            info["width"] = w
            info["height"] = h
            if w < 200 or h < 200:
                info["ok"] = False
                info["reason"] = "फोटोचे रिझोल्युशन खूप कमी आहे (किमान 200x200 px)."
                return info
            gray = img.convert("L")
            mean_brightness = ImageStat.Stat(gray).mean[0]
            info["brightness"] = round(mean_brightness, 1)
            if mean_brightness < 45:
                info["ok"] = False
                info["reason"] = "फोटो खूप अंधारलेला आहे. सकाळच्या प्रकाशात पुन्हा फोटो घ्या."
    except ImportError:
        info["pillow_installed"] = False

    return info


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python image_check.py <path-to-leaf-image>")
        sys.exit(1)
    result = check_image(Path(sys.argv[1]))
    print(json.dumps(result, ensure_ascii=False, indent=2))
