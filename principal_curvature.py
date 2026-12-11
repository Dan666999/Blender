#计算主曲率（脚本）
'''step1:blender中选择需要计算的网格物体，确认类型是mesh
   step2:若只计算局部区域，按Tab进入编辑模式，选中对应的顶点
   step3:打开脚本，输入下面程序运行'''

import bpy
import bmesh
import numpy as np
import math
from mathutils import Vector
# ==================================================
# 1. 用户参数
# ==================================================
# 邻域环数
# 1：一环邻域
# 2：二环邻域（推荐）
NEIGHBOR_RINGS = 2
# 最少拟合点数
MIN_POINTS = 6
# 曲率符号
# -1：外法向的凸球面曲率为正
# +1：采用相反符号
CURVATURE_SIGN = -1.0

# 结果文本名称
OUTPUT_NAME = "Principal_Curvature_Results"

# 控制台显示的最大顶点数
PRINT_LIMIT = 20
# ==================================================
# 2. 获取网格
# ==================================================
obj = bpy.context.active_object
if obj is None or obj.type != 'MESH':
    raise RuntimeError("请先选择一个 Mesh 网格物体")
is_edit = (obj.mode == 'EDIT')
if is_edit:
    bm = bmesh.from_edit_mesh(obj.data)
    own_bmesh = False
else:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    own_bmesh = True
try:
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.normal_update()

    verts = list(bm.verts)
    if is_edit:
        targets = [v for v in verts if v.select]
    else:
        targets = verts
    if not targets:
        raise RuntimeError("没有选中的顶点")
    # ==============================================
    # 3. 世界坐标和法向变换
    # ==============================================
    M = obj.matrix_world.copy()
    M3 = M.to_3x3()
    if abs(M3.determinant()) < 1e-12:
        raise RuntimeError("物体变换矩阵不可逆")
    Nmat = M3.inverted().transposed()
    # 处理负行列式变换
    orientation = (
        1.0 if M3.determinant() > 0 else -1.0
    )
    positions = {
        v: M @ v.co
        for v in verts
    }
    normals = {}
    for v in verts:
        n = Nmat @ v.normal
        n *= orientation
        if n.length > 1e-12:
            n.normalize()
        normals[v] = n
    # ==============================================
    # 4. 获取顶点的 k 环邻域
    # ==============================================
    def get_neighbors(vertex, rings=2):
        visited = {vertex}
        frontier = {vertex}
        for _ in range(rings):
            next_frontier = set()
            for v in frontier:
                for edge in v.link_edges:
                    neighbor = edge.other_vert(v)
                    if neighbor not in visited:
                       next_frontier.add(neighbor)
            visited.update(next_frontier)
            frontier = next_frontier
            if not frontier:
                break
        visited.remove(vertex)
        return list(visited)
    # ==============================================
    # 5. 构造局部正交坐标系
    # ==============================================
    def local_frame(normal):
        n = normal.copy()
        if n.length < 1e-12:
            return None
        n.normalize()
        if abs(n.x) < 0.9:
            axis = Vector((1.0, 0.0, 0.0))
        else:
            axis = Vector((0.0, 1.0, 0.0))
        e1 = axis - axis.dot(n) * n
        e1.normalize()
        e2 = n.cross(e1)
        e2.normalize()
        return e1, e2, n
    # ==============================================
    # 6. 二次曲面拟合及曲率计算
    # ==============================================
    def principal_curvatures(vertex):
        neighbors = get_neighbors(
            vertex,
            NEIGHBOR_RINGS
        )
        if len(neighbors) < MIN_POINTS:
            return None

        frame = local_frame(normals[vertex])
        if frame is None:
            return None
        e1, e2, n = frame
        origin = positions[vertex]
        samples = []
        for nb in neighbors:
            d = positions[nb] - origin
            x = d.dot(e1)
            y = d.dot(e2)
            z = d.dot(n)
            samples.append((x, y, z))
        samples = np.asarray(
            samples,
            dtype=float
        )
        # 使用局部特征长度归一化，提高稳定性
        xy_radius = np.linalg.norm(
            samples[:, :2],
            axis=1
        )
        h = float(np.max(xy_radius))
        if h < 1e-12:
            return None
        x = samples[:, 0] / h
        y = samples[:, 1] / h
        z = samples[:, 2] / h

        # 拟合：
        # z = 0.5*a*x² + b*xy + 0.5*c*y²
        #     + d*x + e*y
        A = np.column_stack([
            0.5 * x * x,
            x * y,
            0.5 * y * y,
            x,
            y
        ])
        # 距离加权最小二乘
        r = np.sqrt(x*x + y*y)
        weights = 1.0 / np.maximum(r, 0.2)
        Aw = A * weights[:, None]
        zw = z * weights
        coefficients, _, rank, _ = np.linalg.lstsq(
            Aw,
            zw,
            rcond=None
        )
        if rank < 5:
            return None
        if np.linalg.cond(Aw) > 1e9:
            return None
        # 恢复到真实尺度
        fxx = coefficients[0] / h
        fxy = coefficients[1] / h
        fyy = coefficients[2] / h

        fx = coefficients[3]
        fy = coefficients[4]
        # 第一基本形式
        I = np.array([
            [1.0 + fx*fx, fx*fy],
            [fx*fy, 1.0 + fy*fy]
        ])
        # 第二基本形式
        factor = math.sqrt(
            1.0 + fx*fx + fy*fy
        )
        II = np.array([
            [fxx, fxy],
            [fxy, fyy]
        ]) / factor
        # 形算子（指定符号约定）
        S = CURVATURE_SIGN * np.linalg.solve(I, II)
        # 二阶特征方程
        trace = float(np.trace(S))
        determinant = float(np.linalg.det(S))
        discriminant = max(
            0.0,
            trace*trace - 4.0*determinant
        )
        root = math.sqrt(discriminant)
        k1 = 0.5 * (trace + root)
        k2 = 0.5 * (trace - root)
        H = 0.5 * (k1 + k2)
        K = k1 * k2

        return k1, k2, H, K
    # ==============================================
    # 7. 计算目标顶点
    # ==============================================
    results = []
    failed = []
    for v in targets:
        curvature = principal_curvatures(v)
        if curvature is None:
            failed.append(v.index)
            continue
        k1, k2, H, K = curvature
        results.append((
            v.index,
            k1,
            k2,
            H,
            K
        ))
finally:
    if own_bmesh:
        bm.free()
# ==================================================
# 8. 整理结果
# ==================================================
results.sort(key=lambda row: row[0])

lines = []

lines.append("PRINCIPAL CURVATURE RESULTS")
lines.append("=" * 76)
lines.append("Object: " + obj.name)
lines.append("Neighborhood rings: " + str(NEIGHBOR_RINGS))
lines.append("Selected vertices: " + str(len(targets)))
lines.append("Successful: " + str(len(results)))
lines.append("Failed: " + str(len(failed)))
lines.append("")
lines.append(
    "Vertex       k_max          k_min"
    "          H             K"
)
lines.append("-" * 76)

for idx, k1, k2, H, K in results:
    lines.append(
        f"{idx:<10d}"
        f"{k1:>14.7g}"
        f"{k2:>14.7g}"
        f"{H:>14.7g}"
        f"{K:>14.7g}"
    )

# 统计结果
if results:

    arr = np.asarray(
        [row[1:] for row in results],
        dtype=float
    )

    lines.append("")
    lines.append("=" * 76)
    lines.append("AVERAGE VALUES")

    lines.append(
        f"Mean k_max : {np.mean(arr[:,0]):.9g}"
    )
    lines.append(
        f"Mean k_min : {np.mean(arr[:,1]):.9g}"
    )
    lines.append(
        f"Mean H     : {np.mean(arr[:,2]):.9g}"
    )
    lines.append(
        f"Mean K     : {np.mean(arr[:,3]):.9g}"
    )

if failed:
    lines.append("")
    lines.append("Failed vertex indices:")
    lines.append(str(failed))

report = "\n".join(lines)

# ==================================================
# 9. 保存到 Blender 文本数据块
# ==================================================

text = bpy.data.texts.get(OUTPUT_NAME)

if text is None:
    text = bpy.data.texts.new(OUTPUT_NAME)

text.clear()
text.write(report)

# 在脚本编辑器中直接显示结果
space = bpy.context.space_data

if space is not None and space.type == 'TEXT_EDITOR':
    space.text = text

# 同时输出部分结果
print("\n".join(lines[:PRINT_LIMIT + 10]))
print("\n完整结果保存在:", OUTPUT_NAME)

print("主曲率计算完成")
