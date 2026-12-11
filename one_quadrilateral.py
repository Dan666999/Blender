#画四边形（对角线、中线夹角与边比可变）(脚本)

'''程序可以保证有其中三个点是落在z=0面上的'''

from math import atan2, cos, degrees, hypot, isclose, isfinite, radians, sin
import bpy
from mathutils import Vector
# DIAGONALS 用对角线作输入。BIMEDIANS 用两条对边中点连线作输入。
MODE = "DIAGONALS"
ANGLE_DEG = 60.0       # 输入向量的夹角，单位为度，范围为 (0, 180)
LENGTH_RATIO = 1     # 第一条线段长度 / 第二条线段长度
FIRST_LENGTH = 4.0     # 第一条输入线段的长度，单位为 Blender 单位
DIAGONAL_GAP = 1.6     # 两条对角线所在直线之间的最短距离，必须大于 0

# DIAGONALS 模式中，两条输入线段依次为 AC、BD，取方向 A→C、B→D。
# BIMEDIANS 模式中，两条输入线段依次为 EF、GH，取方向 E→F、G→H。
# E、F 分别是 AB、CD 的中点，G、H 分别是 DA、BC 的中点。

COLLECTION_NAME = "Space Quadrilateral"
GENERATED = "space_quadrilateral_script"
def make_geometry(mode, angle_deg, ratio, first_length, gap):
    if mode not in {"DIAGONALS", "BIMEDIANS"}:
        raise ValueError('MODE 必须是 "DIAGONALS" 或 "BIMEDIANS"。')
    if not isfinite(angle_deg) or not 0 < angle_deg < 180:
        raise ValueError("ANGLE_DEG 必须严格介于 0° 和 180° 之间。")
    for name, value in (("LENGTH_RATIO", ratio), ("FIRST_LENGTH", first_length),
                        ("DIAGONAL_GAP", gap)):
        if not isfinite(value) or value <= 0:
            raise ValueError(f"{name} 必须是有限的正数。")
    second_length = first_length / ratio
    angle = radians(angle_deg)
    first = Vector((first_length, 0, 0))
    second = Vector((second_length * cos(angle), second_length * sin(angle), 0))
    if mode == "DIAGONALS":
        ac, bd = first, second
    else:
        # EF = (AC + BD) / 2，GH = (AC - BD) / 2。
        ac, bd = first + second, first - second

    lower = Vector((0, 0, -gap / 2))
    upper = Vector((0, 0, gap / 2))
    a, c = lower - ac / 2, lower + ac / 2
    b, d = upper - bd / 2, upper + bd / 2

    # 以 AC 为 X 方向，将 ABC 所在平面转到 z=0，并令 D 位于平面上方。
    x_axis = ac.normalized()
    plane_normal = x_axis.cross(b - a).normalized()
    height = bd.dot(plane_normal)
    if not isfinite(height) or height == 0:
        raise ValueError("当前参数在 Blender 坐标精度下会生成共面四边形。")
    if height < 0:
        plane_normal = -plane_normal
    y_axis = plane_normal.cross(x_axis)
    base_y = a.dot(y_axis)
    a = Vector((a.dot(x_axis), 0, 0))
    b = Vector((b.dot(x_axis), b.dot(y_axis) - base_y, 0))
    c = Vector((c.dot(x_axis), 0, 0))
    d = Vector((d.dot(x_axis), d.dot(y_axis) - base_y, abs(height)))

    vertices = dict(A=a, B=b, C=c, D=d)
    midpoints = dict(E=(a + b) / 2, F=(c + d) / 2,
                     G=(d + a) / 2, H=(b + c) / 2)
    # 用实际顶点及中点重新测量两组参数。
    ac, bd = c - a, d - b
    diagonal_metrics = measure_pair(ac, bd)
    midline_metrics = measure_pair(midpoints["F"] - midpoints["E"],
                                   midpoints["H"] - midpoints["G"])
    # AC 是 X 轴上的直线。将 BD 投影到 YZ 平面后测量它到原点的距离。
    actual_gap = abs(b.y) * (d.z / hypot(bd.y, bd.z))
    input_metrics = diagonal_metrics if mode == "DIAGONALS" else midline_metrics
    if (not isclose(input_metrics[0], angle_deg, rel_tol=1e-4, abs_tol=1e-5)
            or not isclose(input_metrics[1], ratio, rel_tol=1e-4)
            or not isclose(input_metrics[2], first_length, rel_tol=1e-4)
            or not isclose(actual_gap, gap, rel_tol=1e-4)):
        raise ValueError("当前参数超出 Blender 坐标的可用精度，请缩小参数差异。")
    return vertices, midpoints, diagonal_metrics, midline_metrics
def measure_pair(first, second):
    length1, length2 = first.length, second.length
    if not all(isfinite(length) and length > 0 for length in (length1, length2)):
        raise ValueError("当前参数导致线段退化或超出 Blender 坐标范围。")
    u, v = first / length1, second / length2
    angle = degrees(atan2(u.cross(v).length, u.dot(v)))
    if not 0 < angle < 180:
        raise ValueError("当前参数在 Blender 坐标精度下会生成共面四边形。")
    return angle, length1 / length2, length1, length2
def link_object(collection, name, data, color):
    obj = bpy.data.objects.new(name, data)
    obj[GENERATED] = True
    obj.color = color
    collection.objects.link(obj)
def draw_line(collection, name, start, end, color, radius):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 3
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(1)
    for point, position in zip(spline.points, (start, end)):
        point.co = (*position, 1.0)
    link_object(collection, name, curve, color)
def main():
    vertices, midpoints, diagonals, midlines = make_geometry(
        MODE, ANGLE_DEG, LENGTH_RATIO, FIRST_LENGTH, DIAGONAL_GAP
    )
    scene = bpy.context.scene
    collection = next((child for child in scene.collection.children
                       if child.get(GENERATED) and child.users == 1), None)
    if collection is None:
        collection = bpy.data.collections.new(COLLECTION_NAME)
        collection[GENERATED] = True
        scene.collection.children.link(collection)
    for obj in list(collection.objects):
        if obj.get(GENERATED):
            collection.objects.unlink(obj)
            if obj.users == 0:
                data = obj.data
                bpy.data.objects.remove(obj)
                if data.users == 0:
                    bpy.data.curves.remove(data)

    colors = {
        "Boundary": (0.9, 0.9, 0.9, 1),
        "Diagonals": (1.0, 0.30, 0.045, 1),
        "Bimedians": (0.035, 0.56, 0.95, 1),
    }
    points = {**vertices, **midpoints}
    span = max(*diagonals[2:], DIAGONAL_GAP)
    for name in ("AB", "BC", "CD", "DA"):
        start, end = name
        draw_line(collection, name, vertices[start], vertices[end], colors["Boundary"],
                  span * 0.008)
    for name, kind in (("AC", "Diagonals"), ("BD", "Diagonals"),
                       ("EF", "Bimedians"), ("GH", "Bimedians")):
        start, end = name
        draw_line(collection, name, points[start], points[end], colors[kind],
                  span * 0.005)

    collection["Input mode"] = MODE
    collection["Diagonal gap"] = DIAGONAL_GAP
    for name, metrics in (("AC, BD", diagonals), ("EF, GH", midlines)):
        angle, ratio, length1, length2 = metrics
        first, second = name.split(", ")
        collection[f"Angle {name} (deg)"] = angle
        collection[f"Length ratio {first}/{second}"] = ratio
        print(f"{name}: angle = {angle:.6f} deg, {first}/{second} = {ratio:.6f}, "
              f"lengths = {length1:.6f}, {length2:.6f}")

    # 对象颜色由实体视图显示。布局工作区也需要单独设置。
    screen = bpy.context.screen
    if screen is not None:
        screens = [screen]
        layout = bpy.data.screens.get("Layout")
        if layout is not None and layout != screen:
            screens.append(layout)
        rotation = Vector((4, -6, 7)).to_track_quat("Z", "Y")
        center = sum(vertices.values(), Vector((0, 0, 0))) / 4
        for target_screen in screens:
            for area in target_screen.areas:
                if area.type != "VIEW_3D":
                    continue
                view = area.spaces.active
                view.shading.type = "SOLID"
                view.shading.color_type = "OBJECT"
                if target_screen == screen:
                    view.region_3d.view_rotation = rotation
                    view.region_3d.view_location = center
                    view.region_3d.view_distance = span * 1.8
                    view.region_3d.view_perspective = "ORTHO"
if __name__ == "__main__":
    main()
