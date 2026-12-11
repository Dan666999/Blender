#编辑模式下，选中四个毫无关系的点，生成面（脚本）

import bpy
from itertools import combinations
from math import atan2
from mathutils import Vector

context = bpy.context
if context.mode != "EDIT_CURVE":
    raise RuntimeError("请进入曲线编辑模式并选中 4 个控制点。")

curves = list(context.objects_in_mode)
collection = context.collection
points = []

# 临时切到物体模式，把编辑中的坐标和选中状态同步到曲线数据。
bpy.ops.object.mode_set(mode="OBJECT")
try:
    for obj in curves:
        for spline in obj.data.splines:
            if spline.type == "BEZIER":
                for point in spline.bezier_points:
                    if point.select_control_point:
                        points.append(obj.matrix_world @ point.co)
            else:
                for point in spline.points:
                    if point.select:
                        points.append(obj.matrix_world @ point.co.to_3d())
finally:
    bpy.ops.object.mode_set(mode="EDIT")

selected_count = len(points)
tolerance = 1e-5  # Blender 单位

unique_points = []
for point in points:
    if all((point - other).length > tolerance for other in unique_points):
        unique_points.append(point)

points = unique_points

if len(points) != 4:
    raise RuntimeError(
        f"选中了 {selected_count} 个控制点，合并重合点后有 "
        f"{len(points)} 个位置。请选中要建面的 4 个位置。"
    )

center = sum(points, Vector((0, 0, 0))) / 4
normal = max(
    ((b - a).cross(c - a) for a, b, c in combinations(points, 3)),
    key=lambda vector: vector.length_squared,
)
if normal.length_squared == 0:
    raise RuntimeError("4 个点在同一条直线上，无法建面。")

normal.normalize()
vertices = [point - center for point in points]
projected = [v - normal * v.dot(normal) for v in vertices]
axis_x = max(projected, key=lambda vector: vector.length_squared).normalized()
axis_y = normal.cross(axis_x)
vertices.sort(key=lambda v: atan2(v.dot(axis_y), v.dot(axis_x)))

mesh = bpy.data.meshes.new("控制点四边面")
mesh.from_pydata(vertices, [], [(0, 1, 2, 3)])
mesh.update()

face_object = bpy.data.objects.new("控制点四边面", mesh)
face_object.location = center
collection.objects.link(face_object)