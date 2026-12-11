#生成面法向（脚本）
'''需要先生成面的四个顶点'''

import bpy
import math
from mathutils import Vector
# ==================================================
# 1. 四边形顶点（世界坐标）
# ==================================================
V1 = Vector((-0.122044,  0.135884, 0.108180))
V2 = Vector((-0.240483,  0.065937, 0.082677))
V3 = Vector((-0.121892, -0.004010, 0.107463))
V4 = Vector((-0.003453,  0.065938, 0.132966))
# ==================================================
# 2. 箭头参数
# ==================================================
# 箭头长度相对于最大对角线长度的比例
LENGTH_RATIO = 0.45
# 箭杆半径 / 箭头总长度
SHAFT_RADIUS_RATIO = 0.018
# 箭头圆锥半径 / 箭头总长度
HEAD_RADIUS_RATIO = 0.065
# 圆锥长度 / 箭头总长度
HEAD_LENGTH_RATIO = 0.22
# 箭头颜色 RGBA
ARROW_COLOR = (0.05, 0.25, 0.9, 1.0)
# 是否反向
REVERSE_NORMAL = False
# 圆柱、圆锥的圆周细分数
SEGMENTS = 48
ARROW_NAME = "Quad_Normal_Arrow"
# ==================================================
# 3. 计算对角线与单位法向量
# ==================================================
d1 = V3 - V1
d2 = V4 - V2
normal = d1.cross(d2)
if normal.length < 1e-10:
    raise ValueError("对角线退化或平行，无法计算法向量")
normal.normalize()
if REVERSE_NORMAL:
    normal = -normal
# ==================================================
# 4. 计算两条对角线交点
# ==================================================
w = V1 - V2
a = d1.dot(d1)
b = d1.dot(d2)
c = d2.dot(d2)
d = d1.dot(w)
e = d2.dot(w)
denom = a * c - b * b
if abs(denom) < 1e-14:
    raise ValueError("两条对角线平行")
t = (b * e - c * d) / denom
s = (a * e - b * d) / denom
P = V1 + t * d1
Q = V2 + s * d2
# 对非共面情况，取最近点的中点
O = (P + Q) * 0.5
if (P - Q).length > 1e-5:
    print("警告：对角线不严格相交，使用最近点中点")
# ==================================================
# 5. 自动计算箭头尺寸
# ==================================================
quad_size = max(d1.length, d2.length)
ARROW_LENGTH = quad_size * LENGTH_RATIO
SHAFT_RADIUS = (
    ARROW_LENGTH * SHAFT_RADIUS_RATIO
)
HEAD_RADIUS = (
    ARROW_LENGTH * HEAD_RADIUS_RATIO
)
HEAD_LENGTH = (
    ARROW_LENGTH * HEAD_LENGTH_RATIO
)
SHAFT_LENGTH = ARROW_LENGTH - HEAD_LENGTH
# ==================================================
# 6. 清除之前生成的法向量箭头
#    不影响其他物体
# ==================================================
old_names = [
    "Normal_Arrow_Shaft",
    "Normal_Arrow_Head",
    ARROW_NAME,
]
for name in old_names:
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
# ==================================================
# 7. 创建箭头材质
# ==================================================
mat_name = "Normal_Arrow_Material"
mat = bpy.data.materials.get(mat_name)
if mat is None:
    mat = bpy.data.materials.new(mat_name)
mat.diffuse_color = ARROW_COLOR
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = ARROW_COLOR
    bsdf.inputs["Roughness"].default_value = 0.35
# ==================================================
# 8. 直接构造箭头网格
#    不使用 bpy.ops，支持在编辑模式下运行
# ==================================================
vertices = []
faces = []
rotation = Vector((0, 0, 1)).rotation_difference(normal)
def add_vertex(x, y, z):
    local = Vector((x, y, z))
    world = O + rotation @ local
    vertices.append(tuple(world))
    return len(vertices) - 1
def add_ring(z, radius):
    ring = []
    for i in range(SEGMENTS):
        angle = 2.0 * math.pi * i / SEGMENTS
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        ring.append(add_vertex(x, y, z))
    return ring
# --------------------------------------------------
# 8.1 箭杆：圆柱
# --------------------------------------------------
ring_bottom = add_ring(0.0, SHAFT_RADIUS)
ring_top = add_ring(SHAFT_LENGTH, SHAFT_RADIUS)
for i in range(SEGMENTS):
    j = (i + 1) % SEGMENTS
    faces.append((
        ring_bottom[i],
        ring_bottom[j],
        ring_top[j],
        ring_top[i]
    ))
# 圆柱底面
faces.append(tuple(reversed(ring_bottom)))
# 圆柱顶面
faces.append(tuple(ring_top))
# --------------------------------------------------
# 8.2 箭头：圆锥
# --------------------------------------------------
ring_head = add_ring(SHAFT_LENGTH, HEAD_RADIUS)
tip = add_vertex(0.0, 0.0, ARROW_LENGTH)
# 圆锥底面
faces.append(tuple(reversed(ring_head)))
# 圆锥侧面
for i in range(SEGMENTS):
    j = (i + 1) % SEGMENTS
    faces.append((
        ring_head[i],
        ring_head[j],
        tip
    ))
# ==================================================
# 9. 创建独立网格物体
# ==================================================
mesh = bpy.data.meshes.new("Quad_Normal_Arrow_Mesh")
mesh.from_pydata(vertices, [], faces)
mesh.update()
arrow = bpy.data.objects.new(ARROW_NAME, mesh)
bpy.context.scene.collection.objects.link(arrow)
arrow.data.materials.append(mat)
# ==================================================
# 10. 设置平滑显示
# ==================================================
for polygon in mesh.polygons:
    if len(polygon.vertices) <= 4:
        polygon.use_smooth = True
# ==================================================
# 11. 输出结果
# ==================================================
print("=" * 45)
print("四边形法向量箭头创建完成")
print("对角线交点 O:", tuple(O))
print("单位法向量 n:", tuple(normal))
print("箭头长度:", ARROW_LENGTH)
print("箭头终点:", tuple(O + normal * ARROW_LENGTH))
print("=" * 45)
