"""
کتابخانه پالت‌ها (فاز ۹) — ذخیره و اشتراک پالت رنگ بین طرح‌ها.
هر پالت فهرستی از رنگ‌هاست: {name, rgb, thread, checked}.
"""
import json
import os

MAX_LIBRARY_COLORS = 256


def default_path() -> str:
    folder = os.path.join(os.path.expanduser("~"), ".carpetstudio")
    return os.path.join(folder, "palette_library.json")


def _blank_store() -> dict:
    return {"palettes": []}


def load_store(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("palettes"), list):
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


def _normalize_color(c: dict) -> dict:
    """اعتبارسنجی و یکدست‌سازی یک رنگ؛ خطا: ValueError."""
    if not isinstance(c, dict):
        raise ValueError("رنگ معتبر نیست.")
    try:
        r, g, b = (int(v) for v in c["rgb"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("کد RGB رنگ معتبر نیست.")
    if not all(0 <= v <= 255 for v in (r, g, b)):
        raise ValueError("کد RGB باید بین ۰ تا ۲۵۵ باشد.")
    checked = c.get("checked", True)
    return {
        "name": str(c.get("name", "بدون نام")),
        "rgb": (r, g, b),
        "thread": str(c.get("thread", "معمولی")),
        "checked": bool(checked),
    }


def _unique_name(store: dict, name: str) -> str:
    existing = {p.get("name") for p in store["palettes"]}
    name = (name or "").strip() or "پالت"
    if name not in existing:
        return name
    i = 2
    while f"{name} ({i})" in existing:
        i += 1
    return f"{name} ({i})"


def list_palettes(path: str) -> list:
    """فهرست پالت‌ها: [{'name', 'count'}]."""
    return [
        {"name": p.get("name", "بدون نام"), "count": len(p.get("colors", []))}
        for p in load_store(path)["palettes"]
    ]


def get_palette(path: str, name: str):
    """برگرداندن فهرست رنگ‌های نرمال‌شده یا None."""
    for p in load_store(path)["palettes"]:
        if p.get("name") == name:
            try:
                colors = [_normalize_color(c) for c in p.get("colors", [])]
            except ValueError:
                return None
            if not colors:
                return None
            return colors
    return None


def add_palette(path: str, name: str, colors: list) -> str:
    """افزودن پالت؛ نام نهایی را برمی‌گرداند. خطا: ValueError."""
    if not isinstance(colors, list) or not colors:
        raise ValueError("پالت خالی است.")
    if len(colors) > MAX_LIBRARY_COLORS:
        raise ValueError(f"حداکثر {MAX_LIBRARY_COLORS} رنگ در هر پالت جا می‌شود.")
    normed = [_normalize_color(c) for c in colors]
    store = load_store(path)
    final_name = _unique_name(store, name)
    store["palettes"].append({
        "name": final_name,
        "colors": [
            {"name": c["name"], "rgb": list(c["rgb"]),
             "thread": c["thread"], "checked": c["checked"]}
            for c in normed
        ],
    })
    save_store(path, store)
    return final_name


def rename_palette(path: str, old_name: str, new_name: str) -> str:
    new_name = (new_name or "").strip()
    if not new_name:
        raise ValueError("نام جدید خالی است.")
    store = load_store(path)
    others = {p.get("name") for p in store["palettes"] if p.get("name") != old_name}
    target = None
    for p in store["palettes"]:
        if p.get("name") == old_name:
            target = p
            break
    if target is None:
        raise KeyError(old_name)
    if new_name in others:
        raise ValueError("این نام قبلاً در کتابخانه هست.")
    target["name"] = new_name
    save_store(path, store)
    return new_name


def delete_palette(path: str, name: str) -> bool:
    store = load_store(path)
    n0 = len(store["palettes"])
    store["palettes"] = [p for p in store["palettes"] if p.get("name") != name]
    if len(store["palettes"]) == n0:
        return False
    save_store(path, store)
    return True