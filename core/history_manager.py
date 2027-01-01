# -*- coding: utf-8 -*-
"""
مدیریت تاریخچه تفاضلی چندلایه (Differential History) — فاز ۵
===============================================================
جایگزین تاریخچه قدیمی که هر قدم یک کپی کامل از کل نقشه می‌گرفت.

مشکل روش قدیمی:
    یک نقشه ۱۰۰۰×۱۵۰۰ گره برابر ۱.۵ مگابایت است. با ۴۰ قدم تاریخچه
    یعنی ۶۰ مگابایت. حالا با آمدن لایه‌ها اگر ۵ لایه داشته باشید،
    این عدد ۳۰۰ مگابایت می‌شود و برنامه از حافظه کم می‌آورد.

روش جدید:
    هر قدم فقط «تفاوت» را ذخیره می‌کند: مختصات گره‌هایی که عوض شدند،
    رنگ قبلی‌شان و رنگ جدیدشان. اگر با یک قلم ۲۰ گره را رنگ کنید،
    به‌جای ۱.۵ مگابایت فقط چند ده بایت ذخیره می‌شود.

    برای عملیات‌هایی که ساختار را عوض می‌کنند (تغییر ابعاد بوم، چرخش،
    افزودن/حذف لایه) تفاضل معنی ندارد؛ آن‌جا خودکار به اسنپ‌شات کامل
    برمی‌گردیم. یعنی بهترین هر دو روش.

سازگاری:
    نام همه متدهای عمومی دقیقاً مثل نسخه قبل است
    (reset / clear / do / undo / redo / jump_to / can_undo / can_redo /
     current_index / total_steps / display_labels)
    پس هیچ‌کدام از فایل‌های دیگر برنامه نیاز به تغییر ندارند.
"""
import copy
import sys

import numpy as np


# آستانه: اگر بیش از این نسبت از گره‌ها عوض شده باشد، تفاضل صرف نمی‌کند
_FULL_SNAPSHOT_RATIO = 0.35


class _Step:
    """یک قدم تاریخچه."""

    __slots__ = ("label", "kind", "payload", "palette", "dims", "active")

    def __init__(self, label, kind, payload, palette, dims, active):
        self.label = label
        self.kind = kind            # "diff" یا "full"
        self.payload = payload
        self.palette = palette
        self.dims = dims
        self.active = active

    def nbytes(self) -> int:
        if self.kind == "full":
            total = 0
            for item in self.payload[0]:
                total += item[1].nbytes + item[2].nbytes
                if len(item) > 6 and item[6] is not None:
                    total += item[6].nbytes
            return total
        total = 0
        for d in self.payload:
            for arr in (d["idx"], d["old_v"], d["new_v"],
                        d["old_k"], d["new_k"]):
                if arr is not None:
                    total += arr.nbytes
        return total


class HistoryManager:
    """تاریخچه نام‌دار با ذخیره‌سازی تفاضلی."""

    def __init__(self, max_entries: int = 40, max_bytes: int = 220 * 1024 * 1024):
        self.max_entries = max(5, int(max_entries))
        self.max_bytes = int(max_bytes)
        self._base_label = "ایجاد طرح"
        self._current_label = None   # نام عملیاتی که به وضعیت فعلی رسید
        self.past = []
        self.future = []
        self._pending = None        # وضعیت گرفته‌شده قبل از عملیات جاری

    # =================================================================
    # کمکی‌ها
    # =================================================================
    @staticmethod
    def _stack_of(model):
        """پشته لایه‌های مدل؛ اگر مدل هنوز لایه ندارد None."""
        return getattr(model, "layers", None)

    @classmethod
    def _capture(cls, model):
        """گرفتن عکس سبک از وضعیت فعلی برای مقایسه بعدی."""
        stack = cls._stack_of(model)
        if stack is None:
            return {
                "single": (model.matrix.copy(),),
                "dims": (model.width, model.height),
            }
        return {
            "layers": [{
                "matrix": l.matrix.copy(),
                "mask": l.mask.copy(),
                "work_area": None if l.work_area is None else l.work_area.copy(),
                "meta": (l.name, l.visible, l.opacity, l.locked),
            } for l in stack.layers],
            "dims": (model.width, model.height),
            "count": len(stack.layers),
            "active": stack.active_index,
        }

    @classmethod
    def _full_payload(cls, model):
        stack = cls._stack_of(model)
        if stack is None:
            return ([("لایه پایه", model.matrix.copy(),
                      np.ones(model.matrix.shape, dtype=bool),
                      True, 1.0, False, None)], 0)
        return stack.snapshot()

    @classmethod
    def _restore_full(cls, model, payload):
        stack = cls._stack_of(model)
        if stack is None:
            model.matrix = payload[0][0][1].copy()
            return
        stack.restore(payload)

    # =================================================================
    # عملیات اصلی
    # =================================================================
    def reset(self, model, label: str = "ایجاد طرح"):
        """شروع تاریخچه تازه (طرح جدید، باز کردن پروژه، بازیابی...)."""
        self._base_label = label or "ایجاد طرح"
        self._current_label = None
        self.past = []
        self.future = []
        self._pending = None

    def clear(self, model, label: str = "وضعیت فعلی"):
        """پاک‌سازی تاریخچه و نگه‌داشتن فقط وضعیت فعلی (آزادسازی حافظه)."""
        self.reset(model, label)

    # -----------------------------------------------------------------
    def do(self, model, label: str = "ویرایش"):
        """ثبت یک قدم جدید — دقیقاً «قبل از اعمال تغییر» صدا زده می‌شود.

        این متد فقط عکس وضعیت قبل را نگه می‌دارد. تفاضل واقعی در اولین
        فرصت بعدی (صدا زدن مجدد do، undo، یا commit) حساب می‌شود.
        این کار باعث می‌شود صدها فراخوانی موجود در برنامه بدون هیچ
        تغییری کار کنند.
        """
        self._commit_pending(model)
        self._pending = {
            "label": label or "ویرایش",
            "before": self._capture(model),
            "palette": copy.deepcopy(model.palette),
        }

    def commit(self, model):
        """نهایی کردن قدم جاری (اختیاری — خودکار هم انجام می‌شود)."""
        self._commit_pending(model)

    def _commit_pending(self, model):
        if self._pending is None:
            return
        p = self._pending
        self._pending = None
        # وضعیت فعلی حاصل همین عملیات است
        self._current_label = p.get("label")
        before = p["before"]

        stack = self._stack_of(model)
        dims_now = (model.width, model.height)
        structural = (before["dims"] != dims_now)

        if stack is not None:
            structural = (structural
                          or before.get("count") != len(stack.layers))
            if not structural:
                for old_layer, new_layer in zip(before["layers"], stack.layers):
                    old_work = old_layer["work_area"]
                    new_work = new_layer.work_area
                    work_changed = (
                        (old_work is None) != (new_work is None)
                        or (old_work is not None and
                            not np.array_equal(old_work, new_work))
                    )
                    meta_changed = old_layer["meta"] != (
                        new_layer.name, new_layer.visible,
                        new_layer.opacity, new_layer.locked)
                    if work_changed or meta_changed:
                        structural = True
                        break

        if structural:
            step = _Step(p["label"], "full", p.get("full_before")
                         or self._payload_from_capture(before),
                         p["palette"], before["dims"],
                         before.get("active", 0))
            self.future.clear()
            self._append(step)
            return

        # ---- محاسبه تفاضل لایه‌به‌لایه ----
        diffs = []
        if stack is None:
            pairs = [(before["single"][0], np.ones(before["single"][0].shape, bool),
                      model.matrix, np.ones(model.matrix.shape, bool))]
        else:
            pairs = []
            for i, l in enumerate(stack.layers):
                old_layer = before["layers"][i]
                pairs.append((old_layer["matrix"], old_layer["mask"],
                              l.matrix, l.mask))

        changed_total = 0
        size_total = 0
        for (om, ok, nm, nk) in pairs:
            ch = (om != nm) | (ok != nk)
            n = int(np.count_nonzero(ch))
            changed_total += n
            size_total += om.size
            idx = np.flatnonzero(ch.ravel()).astype(np.int64) if n else \
                np.empty(0, dtype=np.int64)
            diffs.append({
                "idx": idx,
                "old_v": om.ravel()[idx].copy(),
                "new_v": nm.ravel()[idx].copy(),
                "old_k": ok.ravel()[idx].copy(),
                "new_k": nk.ravel()[idx].copy(),
            })

        if changed_total == 0 and \
                before.get("active", 0) == (stack.active_index if stack else 0):
            # هیچ تغییری رخ نداد و پالت هم دست‌نخورده؟ قدم بی‌فایده است.
            if p["palette"] == model.palette:
                return

        # اگر تغییر خیلی گسترده بود، اسنپ‌شات کامل ارزان‌تر تمام می‌شود
        if size_total and (changed_total / size_total) > _FULL_SNAPSHOT_RATIO:
            step = _Step(p["label"], "full",
                         self._payload_from_capture(before),
                         p["palette"], before["dims"],
                         before.get("active", 0))
        else:
            step = _Step(p["label"], "diff", diffs,
                         p["palette"], before["dims"],
                         before.get("active", 0))
        # Discard the redo branch only after confirming this operation
        # actually changed the model or palette.
        self.future.clear()
        self._append(step)

    @staticmethod
    def _payload_from_capture(before):
        """ساخت اسنپ‌شات کامل از روی عکس گرفته‌شده."""
        if "single" in before:
            m = before["single"][0]
            return ([("لایه پایه", m, np.ones(m.shape, dtype=bool),
                      True, 1.0, False, None)], 0)
        data = [
            (item["meta"][0], item["matrix"], item["mask"],
             item["meta"][1], item["meta"][2], item["meta"][3],
             item["work_area"])
            for item in before["layers"]
        ]
        return (data, before.get("active", 0))

    def _append(self, step):
        self.past.append(step)
        self._enforce_cap()

    # =================================================================
    def undo(self, model) -> bool:
        self._commit_pending(model)
        if not self.past:
            return False
        step = self.past.pop()
        redo_step = self._make_inverse(model, step)
        self._apply_backward(model, step)
        self.future.append(redo_step)
        self._enforce_cap()
        # بعد از واگرد، وضعیت فعلی همان چیزی است که قدم قبلی ساخته بود
        self._current_label = self.past[-1].label if self.past else None
        return True

    def redo(self, model) -> bool:
        self._commit_pending(model)
        if not self.future:
            return False
        step = self.future.pop()
        undo_step = self._make_inverse(model, step)
        self._apply_backward(model, step)
        self.past.append(undo_step)
        self._enforce_cap()
        self._current_label = undo_step.label
        return True

    def _make_inverse(self, model, step):
        """ساخت قدم معکوس (برای پر کردن پشته مقابل)."""
        stack = self._stack_of(model)
        if step.kind == "full":
            return _Step(step.label, "full", self._full_payload(model),
                         copy.deepcopy(model.palette),
                         (model.width, model.height),
                         stack.active_index if stack else 0)
        inv = []
        for d in step.payload:
            inv.append({
                "idx": d["idx"],
                "old_v": d["new_v"], "new_v": d["old_v"],
                "old_k": d["new_k"], "new_k": d["old_k"],
            })
        return _Step(step.label, "diff", inv,
                     copy.deepcopy(model.palette),
                     (model.width, model.height),
                     stack.active_index if stack else 0)

    def _apply_backward(self, model, step):
        """اعمال قدم: برگرداندن مدل به وضعیت ذخیره‌شده در step."""
        stack = self._stack_of(model)

        if step.kind == "full":
            self._restore_full(model, step.payload)
            model.width, model.height = step.dims
            if stack is not None:
                stack.set_active(step.active)
        else:
            if stack is None:
                d = step.payload[0]
                flat = model.matrix.ravel()
                flat[d["idx"]] = d["old_v"]
            else:
                for i, d in enumerate(step.payload):
                    if i >= len(stack.layers):
                        break
                    l = stack.layers[i]
                    if d["idx"].size:
                        l.matrix.ravel()[d["idx"]] = d["old_v"]
                        l.mask.ravel()[d["idx"]] = d["old_k"]
                stack.set_active(step.active)

        model.palette = copy.deepcopy(step.palette)
        if hasattr(model, "on_layers_changed"):
            model.on_layers_changed()

    # =================================================================
    def jump_to(self, model, index: int) -> bool:
        """پرش مستقیم به قدم شماره index (صفر = وضعیت اولیه)."""
        self._commit_pending(model)
        total = len(self.past) + 1 + len(self.future)
        if index < 0 or index >= total:
            return False
        moved = False
        guard = total + 5
        while self.current_index > index and guard > 0:
            if not self.undo(model):
                break
            moved = True
            guard -= 1
        while self.current_index < index and guard > 0:
            if not self.redo(model):
                break
            moved = True
            guard -= 1
        return moved

    # =================================================================
    # اطلاعات نمایشی
    # =================================================================
    @property
    def current_index(self) -> int:
        # A pending operation has already changed the model, even though its
        # history entry is committed lazily.
        return len(self.past) + (1 if self._pending is not None else 0)

    @property
    def total_steps(self) -> int:
        return (len(self.past) + 1 + len(self.future)
                + (1 if self._pending is not None else 0))

    @property
    def can_undo(self) -> bool:
        return len(self.past) > 0 or self._pending is not None

    @property
    def can_redo(self) -> bool:
        return len(self.future) > 0

    def display_labels(self) -> list:
        """برچسب‌های تاریخچه — هر برچسب نام «وضعیتی» است که با کلیک روی
        آن بازگردانده می‌شود، نه نام عملیاتی که بعد از آن انجام شده.

        توضیح باگ قبلی (بند ۱۱ گزارش مدیر پروژه):
            هر ورودی در past وضعیت *قبل از* یک عملیات را نگه می‌دارد ولی
            با نام *همان عملیات* برچسب می‌خورد. نتیجه این بود که کاربر
            روی «رنگ آبی» کلیک می‌کرد و وضعیت قبل از آبی را می‌گرفت،
            و ضمناً وضعیت فعلی اصلاً در فهرست نبود.

            حالا برچسب‌ها یک خانه جابه‌جا می‌شوند تا با وضعیت واقعی
            هم‌خوانی داشته باشند، و «وضعیت فعلی» هم به فهرست اضافه شد.
        """
        labels = [self._base_label]
        # Each past entry names the state reached after that operation.
        labels.extend(step.label for step in self.past)
        # The pending operation has already changed the model but is committed
        # lazily by the next history operation.
        if self._pending is not None:
            labels.append(self._pending["label"])
        # future is a stack: the next redo is at the end, so display it first.
        labels.extend(step.label for step in reversed(self.future))
        return labels

    @staticmethod
    def _deep_size(value, seen):
        """اندازه تقریبی حافظه اشیای نگه‌داری‌شده توسط تاریخچه.

        آرایه‌ها، پالت‌های کپی‌شده، ساختارهای پایتونی و capture عملیات
        در انتظار commit را هم می‌شمارد. اشیای مشترک فقط یک‌بار حساب می‌شوند.
        """
        obj_id = id(value)
        if obj_id in seen:
            return 0
        seen.add(obj_id)
        size = sys.getsizeof(value)

        if isinstance(value, np.ndarray):
            return size
        if isinstance(value, dict):
            return size + sum(
                HistoryManager._deep_size(k, seen) +
                HistoryManager._deep_size(v, seen)
                for k, v in value.items()
            )
        if isinstance(value, (list, tuple, set, frozenset)):
            return size + sum(HistoryManager._deep_size(v, seen) for v in value)
        if hasattr(value, "__dict__"):
            return size + HistoryManager._deep_size(vars(value), seen)
        slots = getattr(type(value), "__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        return size + sum(
            HistoryManager._deep_size(getattr(value, name), seen)
            for name in slots if hasattr(value, name)
        )

    def memory_usage(self) -> int:
        """برآورد بایت‌های زنده و تحت مالکیت تاریخچه، شامل عملیات pending."""
        seen = set()
        total = sum(self._deep_size(step, seen)
                    for step in self.past + self.future)
        if self._pending is not None:
            total += self._deep_size(self._pending, seen)
        return total

    def memory_report(self) -> str:
        usage = self.memory_usage()
        mb = usage / (1024.0 * 1024.0)
        diffs = sum(1 for s in self.past if s.kind == "diff")
        fulls = len(self.past) - diffs
        pending = " + یک عملیات در انتظار ثبت" if self._pending is not None else ""
        over = " — بالاتر از سقف تنظیم‌شده" if usage > self.max_bytes else ""
        return (f"{len(self.past)} قدم واگرد + {len(self.future)} قدم ازنو "
                f"({diffs} تفاضلی، {fulls} کامل){pending} — "
                f"{mb:.1f} مگابایت{over}")

    # =================================================================
    def _enforce_cap(self):
        overflow = (len(self.past) + 1) - self.max_entries
        if overflow > 0:
            dropped = self.past[:overflow]
            del self.past[:overflow]
            if dropped:
                self._base_label = dropped[-1].label

        # Keep the configured byte cap across both undo and redo stacks.
        # Oldest past entries advance the reachable baseline; when no past
        # entry remains, discard the farthest-future redo entries first.
        guard = 200
        while self.memory_usage() > self.max_bytes and guard > 0:
            if self.past:
                dropped = self.past.pop(0)
                self._base_label = dropped.label
            elif self.future:
                self.future.pop(0)
            else:
                break
            guard -= 1
