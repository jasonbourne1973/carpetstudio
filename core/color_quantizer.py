"""
موتور کاهش رنگ هوشمند، رفع لکه‌ها و تولید ریاضی طیف رنگ (Color Quantizer, Filter & Gradient Engine)
"""
import os
import cv2
import numpy as np
import colorsys
import math

class ColorProcessingEngine:
    @staticmethod
    def load_image_file(path: str) -> np.ndarray:
        """
        بارگذاری ایمن و جامع انواع تصاویر با پشتیبانی کامل از حروف و پوشه‌های فارسی در ویندوز
        خروجی: تصویر در فرمت RGB (NumPy ndarray) یا None در صورت نامعتبر بودن
        """
        if not path or not os.path.isfile(path):
            return None

        # روش اول: استفاده از numpy و cv2.imdecode برای دور زدن مشکل مسیرهای یونیکد/فارسی در OpenCV
        try:
            with open(path, "rb") as f:
                file_bytes = np.frombuffer(f.read(), dtype=np.uint8)
            img_bgr = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
            if img_bgr is not None:
                return cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        except Exception:
            pass

        # روش دوم: پشتیبان با کتابخانه Pillow
        try:
            from PIL import Image
            pil_img = Image.open(path).convert("RGB")
            return np.array(pil_img)
        except Exception:
            pass

        return None

    @staticmethod
    def quantize_kmeans_cielab(image_rgb: np.ndarray, n_colors: int = 40, apply_dither: bool = False) -> tuple:
        """
        کاهش رنگ هوشمند در فضای رنگی استاندارد CIELAB جهت حفظ بالاترین کیفیت در چهره و منظره
        خروجی: (quantized_rgb, palette_rgbs, indexed_matrix)
        """
        h, w, _ = image_rgb.shape
        n_colors = max(2, min(256, int(n_colors)))

        # ۱. تبدیل به فضای CIELAB برای تطابق با بینایی چشم انسان
        img_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
        img_lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB)
        pixel_vals = img_lab.reshape((-1, 3)).astype(np.float32)

        # ۲. اجرای الگوریتم K-Means
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.2)
        flags = cv2.KMEANS_PP_CENTERS # مقداردهی هوشمند مراکز خوشه‌ها
        compactness, labels, centers = cv2.kmeans(
            pixel_vals, n_colors, None, criteria, 10, flags
        )

        centers = np.uint8(centers)
        
        # ۳. تبدیل مراکز خوشه‌ها از LAB به RGB برای پالت نهایی
        centers_bgr = cv2.cvtColor(centers.reshape((1, n_colors, 3)), cv2.COLOR_LAB2BGR).reshape((n_colors, 3))
        palette_rgbs = cv2.cvtColor(centers_bgr.reshape((1, n_colors, 3)), cv2.COLOR_BGR2RGB).reshape((n_colors, 3))

        # ماتریس ایندکس گره‌ها
        indexed_matrix = labels.reshape((h, w)).astype(np.uint8)

        # در صورت نیاز به دیترینگ Floyd-Steinberg
        if apply_dither and n_colors <= 64:
            quantized_rgb = ColorProcessingEngine._floyd_steinberg_dither(image_rgb, palette_rgbs)
            # تبدیل تصویر دیتر شده به ایندکس‌ها
            indexed_matrix = ColorProcessingEngine._map_rgb_to_indices(quantized_rgb, palette_rgbs)
        else:
            quantized_rgb = palette_rgbs[indexed_matrix]

        # تبدیل پالت به لیست تاپل‌های پایتون
        palette_list = [tuple(int(c) for c in rgb) for rgb in palette_rgbs]

        return quantized_rgb, palette_list, indexed_matrix

    @staticmethod
    def _floyd_steinberg_dither(image_rgb: np.ndarray, palette_rgbs: np.ndarray) -> np.ndarray:
        """دیترینگ فلوید-اشتاینبرگ — نسخه بهینه‌شده (جست‌وجوی برداری نزدیک‌ترین رنگ).

        الگوریتم ذاتاً ترتیبی است، اما با برداری‌سازی محاسبه فاصله و کاهش
        سربار NumPy، سرعت به‌طور محسوس بالا می‌رود.
        """
        h, w, _ = image_rgb.shape
        img = image_rgb.astype(np.float32)
        pal = palette_rgbs.astype(np.float32)
        out = np.empty((h, w, 3), dtype=np.float32)

        for y in range(h):
            row = img[y]
            for x in range(w):
                old_pixel = row[x].copy()
                dists = ((pal - old_pixel) ** 2).sum(axis=1)
                new_pixel = pal[int(np.argmin(dists))]
                out[y, x] = new_pixel
                error = old_pixel - new_pixel

                if x + 1 < w:
                    row[x + 1] += error * 0.4375          # 7/16
                if y + 1 < h:
                    nrow = img[y + 1]
                    if x - 1 >= 0:
                        nrow[x - 1] += error * 0.1875     # 3/16
                    nrow[x] += error * 0.3125             # 5/16
                    if x + 1 < w:
                        nrow[x + 1] += error * 0.0625     # 1/16

        return np.clip(out, 0, 255).astype(np.uint8)

    @staticmethod
    def _map_rgb_to_indices(image_rgb: np.ndarray, palette_rgbs: np.ndarray) -> np.ndarray:
        h, w, _ = image_rgb.shape
        flat_img = image_rgb.reshape((-1, 3)).astype(float)
        pal = palette_rgbs.astype(float)
        
        dists = np.sum((flat_img[:, np.newaxis, :] - pal[np.newaxis, :, :]) ** 2, axis=2)
        indices = np.argmin(dists, axis=1).astype(np.uint8)
        return indices.reshape((h, w))

    @staticmethod
    def remove_speckles(matrix: np.ndarray, max_island_size: int = 2) -> np.ndarray:
        """فیلتر رفع جزایر رنگی (حذف تک‌گره‌های گم‌شده و لکه‌های کوچک).

        نسخه بهینه‌شده: به‌جای حلقه پایتونی روی تک‌تک گره‌ها، از رأی‌گیری
        برداری همسایه‌ها استفاده می‌شود (ده‌ها برابر سریع‌تر روی نقشه‌های بزرگ).
        """
        if matrix is None or matrix.size == 0:
            return matrix

        h, w = matrix.shape
        cleaned = matrix.copy()
        unique_colors = np.unique(matrix)

        # پدینگ با مقدار نگهبان برای جلوگیری از شمارش خارج از مرز
        SENTINEL = 256
        padded = np.full((h + 2, w + 2), SENTINEL, dtype=np.int16)
        padded[1:h + 1, 1:w + 1] = matrix.astype(np.int16)

        # جمع‌آوری همه گره‌های کوچک همه رنگ‌ها در یک ماسک واحد
        small_mask = np.zeros((h, w), dtype=bool)
        for col_id in unique_colors:
            bin_mask = (matrix == col_id).astype(np.uint8)
            num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(
                bin_mask, connectivity=8
            )
            for lab_idx in range(1, num_labels):
                if stats[lab_idx, cv2.CC_STAT_AREA] <= max_island_size:
                    small_mask |= (labels == lab_idx)

        if not small_mask.any():
            return cleaned

        ys, xs = np.where(small_mask)
        offsets = [(-1, -1), (-1, 0), (-1, 1),
                   (0, -1),           (0, 1),
                   (1, -1),  (1, 0),  (1, 1)]

        # ماتریس همسایه‌ها: (تعداد گره کوچک) × ۸
        neigh = np.empty((len(ys), 8), dtype=np.int16)
        for i, (dy, dx) in enumerate(offsets):
            neigh[:, i] = padded[ys + 1 + dy, xs + 1 + dx]

        own = matrix[ys, xs].astype(np.int16)
        # همسایه معتبر = خارج از مرز نباشد و هم‌رنگ خود گره نباشد
        valid = (neigh != SENTINEL) & (neigh != own[:, None])

        for row in range(len(ys)):
            candidates = neigh[row][valid[row]]
            if candidates.size:
                vals, counts = np.unique(candidates, return_counts=True)
                cleaned[ys[row], xs[row]] = vals[np.argmax(counts)]

        return cleaned

    # نام قدیمی برای سازگاری با کدهای قبلی
    remove_speckle_islands = remove_speckles

    @staticmethod
    def generate_gradient(start_rgb: tuple, end_rgb: tuple, steps: int = 8, algorithm: str = "cosine") -> list:
        """جعبه طیف‌ساز ریاضی: تولید طیف یکدست بین دو رنگ"""
        steps = max(2, int(steps))
        gradient = []

        if algorithm == "cosine":
            for i in range(steps):
                t = i / (steps - 1)
                ft = (1.0 - math.cos(t * math.pi)) * 0.5
                r = int(start_rgb[0] * (1.0 - ft) + end_rgb[0] * ft)
                g = int(start_rgb[1] * (1.0 - ft) + end_rgb[1] * ft)
                b = int(start_rgb[2] * (1.0 - ft) + end_rgb[2] * ft)
                gradient.append((r, g, b))

        elif algorithm == "hsl":
            h1, s1, l1 = colorsys.rgb_to_hls(start_rgb[0]/255.0, start_rgb[1]/255.0, start_rgb[2]/255.0)
            h2, s2, l2 = colorsys.rgb_to_hls(end_rgb[0]/255.0, end_rgb[1]/255.0, end_rgb[2]/255.0)

            dh = h2 - h1
            if dh > 0.5:
                dh -= 1.0
            elif dh < -0.5:
                dh += 1.0

            for i in range(steps):
                t = i / (steps - 1)
                h = (h1 + t * dh) % 1.0
                s = s1 + t * (s2 - s1)
                l = l1 + t * (l2 - l1)
                r, g, b = colorsys.hls_to_rgb(h, l, s)
                gradient.append((int(r * 255), int(g * 255), int(b * 255)))

        else:
            for i in range(steps):
                t = i / (steps - 1)
                r = int(start_rgb[0] + t * (end_rgb[0] - start_rgb[0]))
                g = int(start_rgb[1] + t * (end_rgb[1] - start_rgb[1]))
                b = int(start_rgb[2] + t * (end_rgb[2] - start_rgb[2]))
                gradient.append((r, g, b))

        return gradient