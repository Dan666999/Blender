#输出指定面的四顶点（python控制台）

'''Step1:选中网格物体，按Tab进入编辑模式
Step2:按3切换面选择模式
Step3:选中需要获取顶点坐标的四边形面
Step4:按Shift+F4,将当前区域切换到Python控制台
Step5:输入下面代码并回车'''

import bpy, bmesh
obj = bpy.context.edit_object
bm = bmesh.from_edit_mesh(obj.data)
face = next(f for f in bm.faces if f.select and len(f.verts) == 4)
result = "\n".join(f"V{i} = Vector({tuple(round(c, 6) for c in (obj.matrix_world @ v.co))})" for i, v in enumerate(face.verts, 1))
print(result)
bpy.context.window_manager.clipboard = result
