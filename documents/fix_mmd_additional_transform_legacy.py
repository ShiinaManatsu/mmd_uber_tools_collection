import bpy


SKIP_BONE_NAMES = {
    # Shoulder C
    '左肩C', '右肩C', '肩C.L', '肩C.R', '肩C_L', '肩C_R',
    # Eye return
    '左目戻', '右目戻', '目戻.L', '目戻.R', '目戻_L', '目戻_R',
    # Waist cancel
    '腰キャンセル左', '腰キャンセル右', '腰キャンセル.L', '腰キャンセル.R', '腰キャンセル_L', '腰キャンセル_R',
}


def _enum_identifiers(rna_owner, prop_name):
    if prop_name not in rna_owner.bl_rna.properties:
        return []
    return [item.identifier for item in rna_owner.bl_rna.properties[prop_name].enum_items]


def _can_set_enum(rna_owner, prop_name, value):
    return value in _enum_identifiers(rna_owner, prop_name)


def migrate_mmd_additional_transform_constraints(only_selected_armature=False):
    """
    Migrate old mmd_tools additional transform constraints to behavior from PR #292.

    Rules applied:
    - For TRANSFORM constraints named mmd_additional_rotation:
      - from_rotation_mode: ZYX if influence < 0 else XYZ
      - to_euler_order: XYZ
      - mix_mode_rot: AFTER (if enum supported)
      - mix_mode: set to AFTER only when enum supports it (most versions do not)

    Returns a dict report.
    """
    checked = 0
    updated = 0
    skipped_no_after_mix_mode_rot = 0
    skipped_special_bone_name = 0
    details = []

    objects = bpy.context.selected_objects if only_selected_armature else bpy.data.objects

    for obj in objects:
        if obj.type != 'ARMATURE' or not obj.pose:
            continue

        for pbone in obj.pose.bones:
            for c in pbone.constraints:
                if c.type != 'TRANSFORM':
                    continue
                if c.name != 'mmd_additional_rotation':
                    continue
                if pbone.name in SKIP_BONE_NAMES:
                    skipped_special_bone_name += 1
                    continue

                checked += 1
                changed = []

                target_from = 'ZYX' if float(c.influence) < 0.0 else 'XYZ'

                if hasattr(c, 'from_rotation_mode') and c.from_rotation_mode != target_from:
                    c.from_rotation_mode = target_from
                    changed.append(f'from_rotation_mode={target_from}')

                if hasattr(c, 'to_euler_order') and c.to_euler_order != 'XYZ':
                    c.to_euler_order = 'XYZ'
                    changed.append('to_euler_order=XYZ')

                if hasattr(c, 'mix_mode_rot'):
                    if _can_set_enum(c, 'mix_mode_rot', 'AFTER'):
                        if c.mix_mode_rot != 'AFTER':
                            c.mix_mode_rot = 'AFTER'
                            changed.append('mix_mode_rot=AFTER')
                    else:
                        skipped_no_after_mix_mode_rot += 1

                # Optional compatibility branch:
                # Some constraints expose mix_mode but usually only REPLACE/ADD.
                if hasattr(c, 'mix_mode') and _can_set_enum(c, 'mix_mode', 'AFTER'):
                    if c.mix_mode != 'AFTER':
                        c.mix_mode = 'AFTER'
                        changed.append('mix_mode=AFTER')

                if changed:
                    updated += 1
                    details.append({
                        'armature': obj.name,
                        'bone': pbone.name,
                        'constraint': c.name,
                        'influence': float(c.influence),
                        'changed': changed,
                    })

    for area in bpy.context.screen.areas if bpy.context.screen else []:
        area.tag_redraw()

    report = {
        'checked_constraints': checked,
        'updated_constraints': updated,
        'skipped_no_after_mix_mode_rot': skipped_no_after_mix_mode_rot,
        'skipped_special_bone_name': skipped_special_bone_name,
        'details': details,
    }

    print('=== mmd additional transform migration ===')
    print(f"Checked constraints: {checked}")
    print(f"Updated constraints: {updated}")
    print(f"Skipped (special bone names): {skipped_special_bone_name}")
    print(f"Skipped (mix_mode_rot has no AFTER enum): {skipped_no_after_mix_mode_rot}")
    for row in details:
        print(
            f"- {row['armature']} | {row['bone']} | inf={row['influence']:.3f} => "
            + ', '.join(row['changed'])
        )

    return report


if __name__ == '__main__':
    migrate_mmd_additional_transform_constraints(only_selected_armature=False)
