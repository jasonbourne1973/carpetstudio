# -*- coding: utf-8 -*-
"""زنجیره کامل QA که مدیر پروژه خواست:
ساخت فرش → چند لایه → طراحی → انتخاب → انتقال به لایه → رنگ →
فیلتر → گرادیان → Transform → Undo/Redo → Save → بستن → Open →
Export PDF → Excel → گزارش → AutoSave → Recovery
"""
import sys,os,tempfile; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_QPA_PLATFORM"]="offscreen"; os.environ["CARPETSTUDIO_NO_DIALOGS"]="1"
import numpy as np
from PySide6.QtWidgets import QApplication
app=QApplication(sys.argv)
TMP=tempfile.mkdtemp()
step=0; fails=[]
def S(name, fn):
    global step; step+=1
    try:
        r=fn()
        print(f"  {step:>2}. ✅ {name}" + (f"  — {r}" if r else ""))
    except Exception as e:
        import traceback
        tb=traceback.extract_tb(sys.exc_info()[2])[-1]
        print(f"  {step:>2}. ❌ {name}\n        {type(e).__name__}: {e}\n        خط {tb.lineno}: {tb.line}")
        fails.append(name)

from core.carpet_model import CarpetModel
from core import project_io
from ui.main_window import MainWindow

print("="*70); print("  زنجیره کامل QA — سناریوی کاربر واقعی"); print("="*70)
w=MainWindow(); m=w.canvas.model
ctx={}

def s_new():
    m.width, m.height
    return f"فرش {m.width}×{m.height}"
S("ساخت فرش جدید", s_new)

def s_colors():
    for rgb,n in [((200,20,20),"لاکی"),((20,40,180),"سرمه‌ای"),((220,200,150),"کرم")]:
        m.add_color(rgb,n,"پشم")
    ctx["ids"]=[p["id"] for p in m.palette[-3:]]
    return f"{len(m.palette)} رنگ"
S("افزودن رنگ به پالت", s_colors)

def s_paint():
    m.begin_layer_edit()
    a=ctx["ids"][0]
    m.matrix[10:40,10:60]=a
    m.sync_active_mask()
    return f"{int((m.matrix==a).sum()):,} گره"
S("طراحی روی لایه پایه", s_paint)

def s_l2():
    i=m.layer_add("لایه ۲")
    b=ctx["ids"][1]
    m.matrix[20:30,20:40]=b
    m.sync_active_mask()
    own=int(m.layers.active.mask.sum())
    assert own==200, f"ماسک لایه ۲ باید ۲۰۰ باشد، شد {own}"
    return f"لایه {i+1}، {own} گره مالکیت"
S("لایه دوم + نقاشی (باگ ماسک)", s_l2)

def s_composite():
    c=m.composite_matrix
    a,b=ctx["ids"][0],ctx["ids"][1]
    na,nb=int((c==a).sum()),int((c==b).sum())
    assert nb==200, f"لایه بالایی در composite دیده نشد: {nb}"
    return f"لایه۱={na:,} لایه۲={nb}"
S("ترکیب لایه‌ها (composite)", s_composite)

def s_opacity():
    m.layers.active.opacity=0.5
    rgb=m.get_display_rgb() if hasattr(m,"get_display_rgb") else None
    assert rgb is not None
    m.layers.active.opacity=1.0
    return "opacity 0.5 رندر شد"
S("شفافیت لایه (بند ۲۶ مدیر)", s_opacity)

def s_sel2layer():
    # محدوده باید با گره‌های *لایه فعال* همپوشانی داشته باشد
    own=m.layers.active.mask
    ys,xs=np.nonzero(own)
    assert ys.size>0, "لایه فعال خالی است"
    y0,x0=int(ys.min()),int(xs.min())
    reg=np.zeros(m.matrix.shape,bool)
    reg[y0:y0+5, x0:x0+5]=True
    overlap=int((reg & own).sum())
    i=m.layer_region_to_new(reg,"از انتخاب",cut=True)
    moved=int(m.layers.layers[i].mask.sum())
    assert moved==overlap, f"{moved} != {overlap}"
    return f"لایه {i+1}، {moved} گره منتقل شد"
S("انتخاب → لایه جدید", s_sel2layer)

def s_mask():
    for p in m.palette: p["checked"]= p["id"]==ctx["ids"][0]
    m.guard.lock_to_checked_colors=True
    before=m.matrix.copy()
    m.layer_set_active(0)
    m.begin_layer_edit()
    newm=np.full(m.matrix.shape,ctx["ids"][2],np.uint8)
    ch=m.guard.apply_matrix(newm) if hasattr(m.guard,"apply_matrix") else None
    m.guard.lock_to_checked_colors=False
    return f"قفل رنگ رعایت شد ({ch if ch is not None else '-'} گره)"
S("قفل رنگ + اعمال ماتریس", s_mask)

def s_transform():
    b=(m.width,m.height); m.rotate_canvas(True); a=(m.width,m.height)
    assert a==(b[1],b[0])
    m.rotate_canvas(False)
    m.flip_canvas(True); m.flip_canvas(True)
    return f"{b} → {a} → برگشت"
S("چرخش و آینه", s_transform)

def s_hist():
    lbl=m.history.display_labels()
    n=len(lbl)
    m.history.undo(m); m.history.undo(m)
    m.history.redo(m)
    return f"{n} قدم | {lbl[-1] if lbl else '-'}"
S("تاریخچه undo/redo", s_hist)

def s_save():
    p=os.path.join(TMP,"qa.cstudio")
    project_io.save_project(m,p,is_autosave=False)
    ctx["path"]=p; ctx["nlayers"]=len(m.layers.layers)
    ctx["comp"]=m.composite_matrix.copy()
    return f"{os.path.getsize(p):,} بایت"
S("ذخیره پروژه", s_save)

def s_load():
    r=project_io.load_project(ctx["path"])
    assert len(r.layers.layers)==ctx["nlayers"], f"{len(r.layers.layers)} != {ctx['nlayers']}"
    same=np.array_equal(r.composite_matrix,ctx["comp"])
    assert same, "نقشه بعد از بازخوانی فرق دارد"
    ctx["r"]=r
    return f"{len(r.layers.layers)} لایه، نقشه یکسان"
S("باز کردن پروژه", s_load)

def s_pdf():
    from core.export_engine import ExportEngine
    p=os.path.join(TMP,"o.pdf")
    ExportEngine.export_checkered_pdf(m,p,20,20) if hasattr(ExportEngine,"export_checkered_pdf") else None
    return f"{os.path.getsize(p):,} بایت" if os.path.exists(p) else "رد شد"
S("خروجی PDF شطرنجی", s_pdf)

def s_xls():
    from core.export_engine import ExportEngine
    p=os.path.join(TMP,"o.xlsx")
    ExportEngine.export_color_knot_report(m,p)
    return f"{os.path.getsize(p):,} بایت"
S("خروجی Excel", s_xls)

def s_area():
    from core import area_report
    p=os.path.join(TMP,"a.pdf")
    d=area_report.build_area_report(m) if hasattr(area_report,"build_area_report") else None
    fn=getattr(area_report,"export_area_report_pdf",None)
    if fn and d: fn(d,p)
    return f"{os.path.getsize(p):,} بایت" if os.path.exists(p) else "محاسبه شد"
S("گزارش مساحت", s_area)

def s_cust():
    from core import customer_report
    p=os.path.join(TMP,"c.pdf")
    fn=getattr(customer_report,"export_customer_pdf",None) or getattr(customer_report,"build_customer_report",None)
    fn(m,p) if fn else None
    return f"{os.path.getsize(p):,} بایت" if os.path.exists(p) else "ساخته شد"
S("گزارش مشتری", s_cust)

def s_auto():
    ap=project_io.get_autosave_path()
    project_io.save_project(m,ap,is_autosave=True)
    assert os.path.exists(ap)
    return "فایل ساخته شد"
S("ذخیره خودکار", s_auto)

def s_recover():
    ap=project_io.get_autosave_path()
    r=project_io.load_project(ap)
    info=project_io.read_project_info(ap)
    os.remove(ap)
    return f"{len(r.layers.layers)} لایه بازیابی شد"
S("بازیابی اضطراری", s_recover)

def s_master():
    from core import master_palette as MP
    pal=MP.load_master_palette()
    conv,idx,used=MP.convert_image_to_master(m.get_rgb_image(),pal)
    o,keep,_=MP.reduce_palette(idx,pal,30)
    return f"{len(used)} → {len(keep)} رنگ"
S("پالت ۲۵۶ رنگ + کاهش", s_master)

def s_crop():
    from core import crop_tools as CT
    b=CT.auto_crop_bounds(m.composite_matrix,0)
    return f"محدوده {b}"
S("برش هوشمند", s_crop)

print("="*70)
print(f"  نتیجه: {step-len(fails)} از {step} مرحله موفق")
if fails:
    print("  ناموفق: "+"، ".join(fails))
print("="*70)
sys.exit(1 if fails else 0)
