#切割虚线（脚本）
'''需要先选定线段，再点击脚本的运行'''
import bpy
from collections import defaultdict
# ==========================================
# 1. 参数
# ==========================================
DASH_LENGTH = 0.010   #切割段的长度
GAP_LENGTH = 0.006    #切割每段的小间距
BEVEL_RADIUS = 0.0012
SAMPLE_RESOLUTION = 64
HIDE_ORIGINAL = True
# ==========================================
# 2. 获取原曲线
# ==========================================
obj = bpy.context.active_object
if obj is None or obj.type != 'CURVE':
    raise RuntimeError("请选中一个 Curve 曲线对象")
if DASH_LENGTH <= 0 or GAP_LENGTH <= 0:
    raise ValueError("虚线长度和间隔必须大于零")
if obj.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
# ==========================================
# 3. 建立临时无厚度曲线
# ==========================================
temp_data = obj.data.copy()
temp_data.dimensions = '3D'
temp_data.extrude = 0.0
temp_data.bevel_mode = 'ROUND'
temp_data.bevel_depth = 0.0
temp_data.bevel_object = None
temp_data.taper_object = None
for sp in temp_data.splines:
    if sp.type in {'NURBS', 'BEZIER'}:
        sp.resolution_u = max(
            sp.resolution_u,
            SAMPLE_RESOLUTION
        )
temp_obj = bpy.data.objects.new(
    "_Dash_Temporary",
    temp_data
)
bpy.context.scene.collection.objects.link(temp_obj)
temp_obj.matrix_world = obj.matrix_world.copy()
# ==========================================
# 4. 求值获得曲线中心线
# ==========================================
vertices = []
edges = []
try:
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = temp_obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    if mesh is None:
        raise RuntimeError("NURBS 曲线求值失败")
    try:
        vertices = [
            v.co.copy() for v in mesh.vertices
        ]
        edges = [
            tuple(e.vertices) for e in mesh.edges
        ]
    finally:
        eval_obj.to_mesh_clear()
finally:
    bpy.data.objects.remove(
        temp_obj,
        do_unlink=True
    )
    if temp_data.users == 0:
        bpy.data.curves.remove(temp_data)
if not edges:
    raise RuntimeError(
        "未提取到曲线中心线。"
        "请确认对象是普通 NURBS 曲线，"
        "而不是 NURBS 曲面。"
    )
# ==========================================
# 5. 重建有序折线
# ==========================================
adj = defaultdict(list)
def key(a, b):
    return (min(a, b), max(a, b))
unused = set()
for a, b in edges:
    adj[a].append(b)
    adj[b].append(a)
    unused.add(key(a, b))
paths = []
while unused:
    endpoints = [
        i for i, neighbors in adj.items()
        if sum(
            key(i, j) in unused
            for j in neighbors
        ) == 1
    ]
    if endpoints:
        start = endpoints[0]
    else:
        start = next(iter(unused))[0]
    path = [start]
    current = start
    while True:
        candidates = [
            j for j in adj[current]
            if key(current, j) in unused
        ]
        if not candidates:
            break
        nxt = candidates[0]
        unused.remove(key(current, nxt))
        path.append(nxt)
        current = nxt
    if len(path) > 1:
        paths.append([
            vertices[i] for i in path
        ])
# ==========================================
# 6. 按弧长切分
# ==========================================
def create_dashes(points):
    dashes = []
    current = []
    drawing = True
    remaining = DASH_LENGTH
    for i in range(len(points) - 1):
        A = points[i]
        B = points[i + 1]
        length = (
            obj.matrix_world @ B
            - obj.matrix_world @ A
        ).length
        if length < 1e-10:
            continue
        traveled = 0.0
        while traveled < length - 1e-10:
            step = min(
                remaining,
                length - traveled
            )
            p0 = A.lerp(B, traveled / length)
            p1 = A.lerp(
                B,
                (traveled + step) / length
            )
            if drawing:
                if not current:
                    current.append(p0.copy())
                current.append(p1.copy())
            traveled += step
            remaining -= step
            if remaining <= 1e-10:
                if drawing and len(current) > 1:
                    dashes.append(current)
                current = []
                drawing = not drawing
                remaining = (
                    DASH_LENGTH if drawing
                    else GAP_LENGTH
                )
    if len(current) > 1:
        dashes.append(current)
    return dashes
# ==========================================
# 7. 建立新的虚线曲线
# ==========================================
new_data = bpy.data.curves.new(
    obj.name + "_Dashed_Data",
    'CURVE'
)
new_data.dimensions = '3D'
new_data.resolution_u = 24
new_data.bevel_mode = 'ROUND'
new_data.bevel_depth = (
    obj.data.bevel_depth
    if obj.data.bevel_depth > 0
    else BEVEL_RADIUS
)
new_data.bevel_resolution = 4
# 复制材质
for mat in obj.data.materials:
    new_data.materials.append(mat)
count = 0
for path in paths:
    for dash in create_dashes(path):
        spline = new_data.splines.new('POLY')
        spline.points.add(len(dash) - 1)
        for i, p in enumerate(dash):
            spline.points[i].co = (
                p.x, p.y, p.z, 1.0
            )
        count += 1
if count == 0:
    bpy.data.curves.remove(new_data)
    raise RuntimeError("没有生成有效虚线")
# ==========================================
# 8. 添加到场景
# ==========================================
new_obj = bpy.data.objects.new(
    obj.name + "_Dashed",
    new_data
)
collection = (
    obj.users_collection[0]
    if obj.users_collection
    else bpy.context.scene.collection
)
collection.objects.link(new_obj)
new_obj.matrix_world = obj.matrix_world.copy()
# ==========================================
# 9. 隐藏原曲线
# ==========================================
if HIDE_ORIGINAL:
    obj.hide_render = True
    obj.hide_set(True)
for selected in bpy.context.selected_objects:
    selected.select_set(False)
new_obj.select_set(True)
bpy.context.view_layer.objects.active = new_obj
print("虚线生成成功")
print("原对象:", obj.name)
print("新对象:", new_obj.name)
print("虚线数量:", count)
