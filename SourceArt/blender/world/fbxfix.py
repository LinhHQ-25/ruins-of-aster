"""fbxfix.py — exporter workaround used by build_world.py (see patch_fbx_bake_hierarchy)."""
def patch_fbx_bake_hierarchy():
    """Work around a Blender FBX exporter bug with bake_space_transform=True ("Apply Transform").

    The exporter computes a parent's FBX local space by calling itself recursively, which applies the axis conversion
    twice for every object whose parent itself has a parent. Such grandchildren end up in Blender coordinates inside
    the FBX (tree LOD meshes stood sideways in the sky, mover axes and lever arms were displaced). For meshes and
    empties whose transforms are all baked, the correct FBX local transform is simply G @ L @ G^-1 (G = global axis
    matrix, L = Blender local matrix), so that is returned directly for every parented object.
    """
    from io_scene_fbx import fbx_utils
    OW = fbx_utils.ObjectWrapper
    if getattr(OW, '_aster_patched', False):
        return
    orig = OW.fbx_object_matrix

    def fbx_object_matrix(self, scene_data, rest=False, local_space=False, global_space=False):
        st = scene_data.settings
        if (st.bake_space_transform and self._tag == 'OB' and not global_space
                and self.use_bake_space_transform(scene_data) and not self.parented_to_armature
                and self.has_valid_parent(scene_data.objects) and self.parent._tag == 'OB'
                and self.parent.use_bake_space_transform(scene_data)):
            L = self.matrix_rest_local if rest else self.matrix_local
            return st.global_matrix @ L @ st.global_matrix_inv
        return orig(self, scene_data, rest=rest, local_space=local_space, global_space=global_space)

    OW.fbx_object_matrix = fbx_object_matrix
    OW._aster_patched = True
