"""
تعریف انواع ابزارها و وضعیت ابزار فعال (Tools Definition) - بروزرسانی فاز ۳
"""
from enum import Enum

class ToolType(Enum):
    HOOK_PEN = "hook_pen"           # قلاب رنگ (قلم طراحی)
    ERASER = "eraser"               # پاک‌کن
    FLOOD_FILL = "flood_fill"       # رنگ‌پاش (سطل رنگ)
    PICKER = "picker"               # برداشتن رنگ (قطره‌چکان)
    RECT_SELECT = "rect_select"     # انتخاب محدوده مستطیلی
    MAGIC_SELECT = "magic_select"    # انتخاب جادویی (عصای جادویی 🪄)
    STAMP_CLONE = "stamp_clone"     # قلم استمپ مقیاس‌دار شطرنجی
    CIRCLE_ARC = "circle_arc"       # رسم دایره و کمان
    BEZIER_CURVE = "bezier_curve"   # رسم منحنی برداری
    TEXT = "text"                   # ابزار درج متن و کتیبه