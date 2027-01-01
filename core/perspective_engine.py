"""
موتور اصلاح پرسپکتیو و صاف‌کردن عکس‌های زاویه‌دار فرش (Perspective Warp Engine)
"""
import cv2
import numpy as np

class PerspectiveEngine:
    @staticmethod
    def warp_four_points(image: np.ndarray, points: list, target_width: int = None, target_height: int = None) -> np.ndarray:
        pts = np.array(points, dtype="float32")
        (tl, tr, br, bl) = pts

        if target_width is None:
            width_a = np.sqrt(((br[0] - bl[0]) ** 2) + ((br[1] - bl[1]) ** 2))
            width_b = np.sqrt(((tr[0] - tl[0]) ** 2) + ((tr[1] - tl[1]) ** 2))
            max_width = max(int(width_a), int(width_b))
        else:
            max_width = int(target_width)

        if target_height is None:
            height_a = np.sqrt(((tr[0] - br[0]) ** 2) + ((tr[1] - br[1]) ** 2))
            height_b = np.sqrt(((tl[0] - bl[0]) ** 2) + ((tl[1] - bl[1]) ** 2))
            max_height = max(int(height_a), int(height_b))
        else:
            max_height = int(target_height)

        dst = np.array([
            [0, 0],
            [max_width - 1, 0],
            [max_width - 1, max_height - 1],
            [0, max_height - 1]
        ], dtype="float32")

        matrix = cv2.getPerspectiveTransform(pts, dst)
        warped = cv2.warpPerspective(image, matrix, (max_width, max_height), flags=cv2.INTER_LANCZOS4)

        return warped