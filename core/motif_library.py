"""
کتابخانه موتیف‌ها (فاز ۸) — ذخیره‌سازی و مدیریت موتیف‌ها مستقل از طرح.
هر موتیف با رنگ واقعی (RGB) ذخیره می‌شود تا در هر طرحی با هر پالتی قابل درج باشد.
"""
import json
import os
import numpy as np

MAX_MOTIF_SIDE = 200  # سقف ابعاد موتیف (گره)


def default_path() -> str:
    folder = os.path.join(os.path.expanduser("~"), ".carpetstudio")
    return os.path.join(folder, "motif_library.json")


def _blank_store() -> dict:
    return {"motifs": []}


def load_store(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("motifs"), list):
            return data
    except (OSError, ValueError):
        pass
    return _blank_store()


def save_store(path: str, store: dict):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False)


def list_motifs(path: str) -> list:
    """فهرست موتیف‌ها: [{'name', 'width', 'height'}]."""
    store = load_store(path)
    return [
        {"name": m.get("name", "بدون نام"),
         "width": int(m.get("width", 0)),
         "height": int(m.get("height", 0))}
        for m in store["motifs"]
    ]


def get_motif(path: str, name: str):
    """برگرداندن (rgb ndarray, width, height) یا None."""
    for m in load_store(path)["motifs"]:
        if m.get("name") == name:
            try:
                rgb = np.array(m["pixels"], dtype=np.uint8)
                h, w = rgb.shape[:2]
                if rgb.shape == (h, w, 3) and h == m.get("height") and w == m.get("width"):
                    return rgb, w, h
            except (ValueError, TypeError, KeyError):
                return None
    return None


def _unique_name(store: dict, name: str) -> str:
    existing = {m.get("name") for m in store["motifs"]}
    name = (name or "").strip() or "موتیف"
    if name not in existing:
        return name
    i = 2
    while f"{name} ({i})" in existing:
        i += 1
    return f"{name} ({i})"


def add_motif(path: str, name: str, rgb: np.ndarray) -> str:
    """افزودن موتیف؛ نام نهایی (یکتا شده) را برمی‌گرداند. خطا: ValueError."""
    rgb = np.asarray(rgb, dtype=np.uint8)
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("آرایه موتیف معتبر نیست.")
    h, w = rgb.shape[:2]
    if h < 1 or w < 1:
        raise ValueError("موتیف خالی است.")
    if max(h, w) > MAX_MOTIF_SIDE:
        raise ValueError(f"ابعاد موتیف حداکثر {MAX_MOTIF_SIDE} گره باشد.")
    store = load_store(path)
    final_name = _unique_name(store, name)
    store["motifs"].append({
        "name": final_name,
        "width": int(w),
        "height": int(h),
        "pixels": rgb.tolist(),
    })
    save_store(path, store)
    return final_name


def rename_motif(path: str, old_name: str, new_name: str) -> str:
    """تغییرنام؛ نام نهایی را برمی‌گرداند. خطا: KeyError / ValueError."""
    new_name = (new_name or "").strip()
    if not new_name:
        raise ValueError("نام جدید خالی است.")
    store = load_store(path)
    others = {m.get("name") for m in store["motifs"] if m.get("name") != old_name}
    target = None
    for m in store["motifs"]:
        if m.get("name") == old_name:
            target = m
            break
    if target is None:
        raise KeyError(old_name)
    if new_name in others:
        raise ValueError("این نام قبلاً در کتابخانه هست.")
    target["name"] = new_name
    save_store(path, store)
    return new_name


def delete_motif(path: str, name: str) -> bool:
    store = load_store(path)
    n0 = len(store["motifs"])
    store["motifs"] = [m for m in store["motifs"] if m.get("name") != name]
    if len(store["motifs"]) == n0:
        return False
    save_store(path, store)
    return True