import os
import json
import datetime
import numpy as np
import pandas as pd

BASE_DIR = r"D:\Projects\国企经济分析\03_丰台环境网格化数智原型"
DATA_DIR = os.path.join(BASE_DIR, "data")
APP_DIR = os.path.join(BASE_DIR, "app")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(APP_DIR, exist_ok=True)

rng = np.random.default_rng(2026)

STREETS = [
    ("卢沟桥街道(靛厂片区)", 1.15),
    ("丰台街道", 0.90),
    ("大红门街道", 1.35),   # Higher volume & slightly higher pressure
    ("长辛店街道", 1.10),
    ("新村街道", 0.85),
    ("方庄街道", 0.78),     # Benchmark high-efficiency subdistrict
    ("看丹街道", 1.05),
    ("云岗街道", 0.95),
]

CATEGORIES = [
    # (类型, SLA时限_小时, 基础均值耗时_小时, 权重)
    ("垃圾清运满溢", 6, 4.2, 0.28),
    ("道路扬尘保洁", 8, 5.5, 0.20),
    ("餐厨垃圾收运", 6, 4.8, 0.16),
    ("公厕设施维保", 24, 15.0, 0.14),
    ("渣土车违规遗撒", 4, 3.6, 0.12),
    ("河道水体漂浮物", 12, 9.2, 0.10),
]

SOURCES = ["12345市民热线", "网格员巡查上报", "AI视频智能识别", "环卫车队上报"]
SOURCE_W = [0.42, 0.30, 0.18, 0.10]

END_DATE = datetime.datetime(2026, 12, 3, 15, 0)
rows = []

cat_names = [c[0] for c in CATEGORIES]
cat_weights = [c[3] for c in CATEGORIES]
cat_map = {c[0]: (c[1], c[2]) for c in CATEGORIES}

for i in range(1, 361):
    st_idx = int(rng.integers(0, len(STREETS)))
    street, st_factor = STREETS[st_idx]
    cat = str(rng.choice(cat_names, p=cat_weights))
    sla_h, base_h = cat_map[cat]
    src = str(rng.choice(SOURCES, p=SOURCE_W))

    # Create timestamp within last 30 days
    offset_hours = int(rng.integers(2, 30 * 24))
    created_dt = END_DATE - datetime.timedelta(hours=offset_hours)

    # Duration model: lognormal-like with street & category difficulty
    # Inject realistic bottlenecks in 大红门街道 & 渣土车违规遗撒 / 河道水体漂浮物
    extra = 1.25 if (street == "大红门街道" and cat in ("垃圾清运满溢", "渣土车违规遗撒")) else 1.0
    duration_h = round(max(0.6, float(rng.gamma(shape=3.2, scale=(base_h * st_factor * extra) / 3.2))), 1)
    is_overdue = duration_h > sla_h

    # Status: 88% closed, 12% in-progress (recent or stuck)
    if offset_hours < 36 and rng.random() < 0.55:
        status = "超时督办中" if is_overdue else "处置中"
    elif is_overdue and rng.random() < 0.25:
        status = "超时督办中"
    else:
        status = "已结案"

    satisfied = (not is_overdue and rng.random() < 0.96) or (is_overdue and rng.random() < 0.62)
    repeat_flag = bool(rng.random() < (0.28 if street in ("大红门街道", "卢沟桥街道(靛厂片区)") else 0.12))

    rows.append({
        "id": f"FT-ENV-{i:04d}",
        "created_at": created_dt.strftime("%Y-%m-%d %H:%M"),
        "date": created_dt.strftime("%Y-%m-%d"),
        "street": street,
        "category": cat,
        "source": src,
        "sla_hours": sla_h,
        "duration_hours": duration_h,
        "is_overdue": is_overdue,
        "status": status,
        "satisfied": satisfied,
        "is_repeat": repeat_flag,
    })

df = pd.DataFrame(rows).sort_values("created_at", ascending=False).reset_index(drop=True)
csv_path = os.path.join(DATA_DIR, "fengtai_env_workorders.csv")
df.to_csv(csv_path, index=False, encoding="utf-8-sig")

js_path = os.path.join(APP_DIR, "data.js")
with open(js_path, "w", encoding="utf-8") as f:
    f.write("window.FENGTAI_ENV_DATA = ")
    json.dump(df.to_dict(orient="records"), f, ensure_ascii=False)
    f.write(";\n")

print(f"[ENV DATA OK] rows={len(df)}, overdue_rate={df['is_overdue'].mean()*100:.1f}%, open_overdue={(df['status']=='超时督办中').sum()}")
