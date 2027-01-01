"""
مدیریت فایل پروژه CarpetStudio با فرمت اختصاصی .cstudio (فاز ۱)
----------------------------------------------------------------
ساختار فایل cstudio یک فایل ZIP است شامل:
    project.json  : مشخصات طرح، ابعاد، رجشمار، پالت رنگی، متادیتا
    matrix.npy    : ماتریس گره‌ها (آرایه نامپای)

این ماژول عمداً به PySide وابسته نیست تا هم در برنامه اصلی و هم در
تست‌ها بدون رابط گرافیکی قابل استفاده باشد.
"""
import io
import json
import os
import zipfile
from datetime import datetime

import numpy as np

PROJECT_FORMAT_VERSION = 3   # فاز ۵: لایه‌ها + محدوده کاری
PROJECT_FILE_SUFFIX = "cstudio"
APP_VERSION = "2.0.0"

AUTOSAVE_FILENAME = "autosave.cstudio"
AUTOSAVE_BACKUP_FILENAME = "autosave.bak.cstudio"


def get_autosave_path() -> str:
    """تنها مسیر رسمی ذخیره خودکار.

    قبلاً دو نام موازی وجود داشت: اینجا autosave.cstudio و در
    main_window نام دیگری به اسم autosave_emergency.cstudio. نتیجه این
    بود که فایل با یک نام نوشته و با نام دیگر جستجو می‌شد.
    از این پس همه جای برنامه باید فقط از همین تابع استفاده کند.
    """
    import os as _os
    d = get_autosave_dir()
    # اگر پوشه هنوز ساخته نشده باشد، ذخیره خودکار بی‌صدا شکست می‌خورد.
    # این دقیقاً همان اتفاقی بود که روی نصب تازه می‌افتاد.
    try:
        _os.makedirs(d, exist_ok=True)
    except OSError:
        pass
    return _os.path.join(d, AUTOSAVE_FILENAME)


def get_autosave_dir() -> str:
    """مسیر پوشه ذخیره خودکار (مخصوص هر کاربر سیستم‌عامل)."""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        folder = os.path.join(base, "CarpetStudio")
    elif sys_platform_is_macos():
        folder = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "CarpetStudio")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
        folder = os.path.join(base, "carpetstudio")
    return os.path.join(folder, "autosave")


def sys_platform_is_macos() -> bool:
    import sys
    return sys.platform == "darwin"


def ensure_suffix(path: str, suffix: str = None) -> str:
    """اطمینان از اینکه مسیر پسوند درست را دارد.

    پارامتر دوم اختیاری است. بعضی جاهای قدیمی برنامه این تابع را با دو
    ورودی صدا می‌زنند: ensure_suffix(path, ".cstudio")
    و بعضی جاها با یک ورودی. هر دو حالت باید کار کند.
    """
    if suffix is None:
        suffix = "." + PROJECT_FILE_SUFFIX
    if not suffix.startswith("."):
        suffix = "." + suffix
    if not path.lower().endswith(suffix.lower()):
        path = path + suffix
    return path


def model_to_dict(model, source_path: str = None) -> dict:
    """تبدیل مدل فرش به دیکشنری قابل ذخیره در project.json."""
    palette_list = []
    for p in model.palette:
        r, g, b = (int(c) for c in p["rgb"])
        palette_list.append({
            "id": int(p["id"]),
            "rgb": [max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b))],
            "name": str(p.get("name", "")),
            "thread": str(p.get("thread", "معمولی")),
            "checked": bool(p.get("checked", True)),
        })

    matrix = np.asarray(model.composite_matrix)
    if matrix.max(initial=0) > 255:
        raise ValueError("کد رنگ بزرگ‌تر از ۲۵۵ در نقشه وجود دارد و در فرمت فعلی ذخیره نمی‌شود.")

    return {
        "format_version": PROJECT_FORMAT_VERSION,
        "app_version": APP_VERSION,
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "source_path": source_path,
        "name": model.name,
        "latin_name": getattr(model, "latin_name", "NewCarpet"),
        "width": int(model.width),
        "height": int(model.height),
        "rajshmar": int(model.rajshmar),
        "knot_per_maghat": int(getattr(model, "knot_per_maghat", 12000)),
        "palette": palette_list,
        # --- فاز ۵ ---
        "layers": [dict(l.meta()) for l in getattr(model, "layers", [])],
        "active_layer": int(getattr(getattr(model, "layers", None),
                                    "active_index", 0)),
    }


def save_project(model, file_path: str, source_path: str = None,
                 is_autosave: bool = False) -> str:
    """ذخیره کامل پروژه در فایل .cstudio. در موفقیت مسیر نهایی را برمی‌گرداند.

    نسخه فرمت ۳:
        علاوه بر ماتریس ترکیبی، ماتریس و ماسک مالکیت هر لایه و در صورت
        وجود، ماسک محدوده کاری آن لایه ذخیره می‌شود.
    """
    file_path = ensure_suffix(file_path)
    model.sync_active_mask()
    data = model_to_dict(model, source_path=source_path or file_path)
    # ذخیره خودکار در فایل مشخص می‌شود تا هنگام بازیابی اضطراری بتوان
    # تشخیص داد این فایل نسخه پشتیبان است نه ذخیره عمدی کاربر.
    data["is_autosave"] = bool(is_autosave)

    matrix = np.asarray(model.composite_matrix, dtype=np.uint8)
    if matrix.shape != (int(model.height), int(model.width)):
        raise ValueError("ابعاد ماتریس با ابعاد طرح هم‌خوانی ندارد.")

    json_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")

    def _npy(arr):
        buf = io.BytesIO()
        np.save(buf, arr, allow_pickle=False)
        return buf.getvalue()

    # اطمینان از وجود پوشه مقصد پیش از نوشتن فایل موقت
    parent = os.path.dirname(os.path.abspath(file_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    tmp_path = file_path + ".tmp"
    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            zf.writestr("project.json", json_bytes)
            zf.writestr("matrix.npy", _npy(matrix))
            for i, layer in enumerate(getattr(model, "layers", [])):
                zf.writestr(f"layer_{i}.npy",
                            _npy(np.asarray(layer.matrix, dtype=np.uint8)))
                # ماسک به‌صورت بیت‌بسته ذخیره می‌شود تا حجم ۸ برابر کمتر شود
                zf.writestr(f"layer_{i}_mask.npy",
                            _npy(np.packbits(layer.mask)))
                if layer.work_area is not None:
                    zf.writestr(f"layer_{i}_work_area.npy",
                                _npy(np.packbits(layer.work_area)))
        os.replace(tmp_path, file_path)
    finally:
        if os.path.isfile(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
    return file_path


def read_project_info(file_path: str) -> dict:
    """خواندن فقط مشخصات (بدون ماتریس) — برای دیالوگ بازیابی اضطراری."""
    with zipfile.ZipFile(file_path, "r") as zf:
        raw = zf.read("project.json")
    return json.loads(raw.decode("utf-8"))


def load_project(file_path: str):
    """باز کردن فایل .cstudio و ساخت CarpetModel کامل."""
    from core.carpet_model import CarpetModel

    if not os.path.isfile(file_path):
        raise ValueError(f"فایل پیدا نشد:\n{file_path}")

    try:
        with zipfile.ZipFile(file_path, "r") as zf:
            names = zf.namelist()
            if "project.json" not in names or "matrix.npy" not in names:
                raise ValueError("این فایل یک پروژه معتبر CarpetStudio نیست.")
            data = json.loads(zf.read("project.json").decode("utf-8"))
            matrix = np.load(io.BytesIO(zf.read("matrix.npy")), allow_pickle=False)
            # --- فاز ۵: خواندن لایه‌ها اگر وجود داشته باشند ---
            metas = data.get("layers") or []
            if not isinstance(metas, list):
                raise ValueError("ساختار لایه‌های ذخیره‌شده نامعتبر است.")
            raw_layers = []
            for i, meta in enumerate(metas):
                if not isinstance(meta, dict):
                    raise ValueError(f"مشخصات لایه {i + 1} نامعتبر است.")
                fn, fm = f"layer_{i}.npy", f"layer_{i}_mask.npy"
                if fn not in names or fm not in names:
                    raise ValueError(
                        f"فایل داده یا ماسک لایه {i + 1} ناقص است؛ "
                        "برای جلوگیری از باز شدن پروژه خالی، بارگذاری متوقف شد.")
                arr = np.load(io.BytesIO(zf.read(fn)), allow_pickle=False)
                packed_mask = np.load(io.BytesIO(zf.read(fm)), allow_pickle=False)
                work_area = None
                fwa = f"layer_{i}_work_area.npy"
                if bool(meta.get("has_work_area", False)):
                    if fwa not in names:
                        raise ValueError(
                            f"محدوده کاری لایه {i + 1} در فایل پروژه وجود ندارد.")
                    work_area = np.load(
                        io.BytesIO(zf.read(fwa)), allow_pickle=False)
                raw_layers.append((arr, packed_mask, work_area))
    except zipfile.BadZipFile:
        raise ValueError("فایل خراب است یا فرمت آن معتبر نیست.")

    fmt = int(data.get("format_version", 0))
    if fmt > PROJECT_FORMAT_VERSION:
        raise ValueError(
            "این پروژه با نسخه جدیدتر CarpetStudio ساخته شده است.\n"
            "لطفاً برنامه را به‌روزرسانی کنید."
        )
    if fmt < 1:
        raise ValueError("نسخه فرمت فایل پشتیبانی نمی‌شود.")
    if fmt >= 2 and not data.get("layers"):
        raise ValueError(
            "اطلاعات لایه‌های پروژه وجود ندارد؛ بارگذاری ماتریس خالی یا ناقص مجاز نیست.")

    width = int(data["width"])
    height = int(data["height"])
    if width <= 0 or height <= 0 or width > 30000 or height > 30000:
        raise ValueError("ابعاد ذخیره‌شده در فایل نامعتبر است.")

    matrix = np.asarray(matrix)
    if matrix.shape != (height, width):
        raise ValueError("ابعاد ماتریس داخل فایل با ابعاد طرح هم‌خوانی ندارد.")
    matrix = matrix.astype(np.uint8, copy=False)

    palette = []
    seen_ids = set()
    for entry in data.get("palette", []):
        cid = int(entry["id"])
        if cid < 0 or cid > 255 or cid in seen_ids:
            raise ValueError("کارت رنگ داخل فایل نامعتبر است.")
        seen_ids.add(cid)
        rgb = tuple(int(max(0, min(255, c))) for c in entry["rgb"])
        if len(rgb) != 3:
            raise ValueError("کارت رنگ داخل فایل نامعتبر است.")
        palette.append({
            "id": cid,
            "rgb": rgb,
            "name": str(entry.get("name", f"رنگ {cid}")),
            "thread": str(entry.get("thread", "معمولی")),
            "checked": bool(entry.get("checked", True)),
        })
    if not palette:
        raise ValueError("کارت رنگ داخل فایل خالی است.")

    used_ids = set(int(v) for v in np.unique(matrix))
    unknown = used_ids - seen_ids
    if unknown:
        raise ValueError(
            "نقشه از رنگ‌هایی استفاده می‌کند که در کارت رنگ فایل نیستند.\n"
            f"کدهای نامعتبر: {sorted(unknown)}"
        )

    model = CarpetModel(
        width=width,
        height=height,
        rajshmar=int(data.get("rajshmar", 50)),
        knot_per_maghat=int(data.get("knot_per_maghat", 12000)),
    )
    model.name = str(data.get("name", "طرح بازیابی‌شده"))
    model.latin_name = str(data.get("latin_name", "RecoveredCarpet"))
    model.palette = palette

    # --- بازسازی لایه‌ها و محدوده کاری ---
    from core.layers import Layer
    metas = data.get("layers") or []
    if metas:
        if len(raw_layers) != len(metas):
            raise ValueError("تعداد فایل‌های لایه با مشخصات پروژه هم‌خوانی ندارد.")
        if len(metas) > 32:
            raise ValueError("تعداد لایه‌های پروژه از حد مجاز بیشتر است.")

        built = []
        expected_bytes = (height * width + 7) // 8
        for i, ((arr, packed, packed_work_area), meta) in enumerate(
                zip(raw_layers, metas)):
            arr = np.asarray(arr, dtype=np.uint8)
            if arr.shape != (height, width):
                raise ValueError(f"ابعاد ماتریس لایه {i + 1} نامعتبر است.")

            packed = np.asarray(packed, dtype=np.uint8).reshape(-1)
            if packed.size != expected_bytes:
                raise ValueError(f"ماسک مالکیت لایه {i + 1} ناقص یا خراب است.")
            mask = np.unpackbits(
                packed, count=height * width).astype(bool).reshape(height, width)

            work_area = None
            if packed_work_area is not None:
                packed_work_area = np.asarray(
                    packed_work_area, dtype=np.uint8).reshape(-1)
                if packed_work_area.size != expected_bytes:
                    raise ValueError(f"محدوده کاری لایه {i + 1} ناقص یا خراب است.")
                work_area = np.unpackbits(
                    packed_work_area, count=height * width
                ).astype(bool).reshape(height, width)

            built.append(Layer(
                meta.get("name", "لایه"),
                arr,
                mask,
                bool(meta.get("visible", True)),
                float(meta.get("opacity", 1.0)),
                bool(meta.get("locked", False)),
                work_area,
            ))

        model.layers.layers = built
        active_index = int(data.get("active_layer", 0))
        if not model.layers.set_active(active_index):
            raise ValueError("شماره لایه فعال در فایل پروژه نامعتبر است.")
        if not np.array_equal(model.layers.composite(), matrix):
            raise ValueError(
                "ماتریس ترکیبی با داده لایه‌های ذخیره‌شده مطابقت ندارد؛ "
                "پروژه احتمالاً ناقص یا ناسازگار است.")
    else:
        # فایل‌های قدیمی بدون ساختار لایه: ماتریس اصلی به لایه پایه منتقل می‌شود.
        model.matrix = matrix.copy()

    model.on_layers_changed()
    model.history.reset(model, "باز کردن پروژه")
    return model