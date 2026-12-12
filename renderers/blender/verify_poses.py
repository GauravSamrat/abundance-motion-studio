"""Checks specific to the Mage idle and Fox walk encounter."""
import json
from math import acos, degrees
from mathutils import Vector
from grounding import contacts, road_surface, seek


def facing_error(direction, expected):
    a, b = direction.xy.normalized(), expected.xy.normalized()
    return round(degrees(acos(max(-1, min(1, a.dot(b))))), 2)


def verify(scene, rig, companion, meshes, other, mage_feet, fox_feet, frame_pair, path):
    surface = road_surface(scene)
    fox = other[0].find_armature()
    strip, = [s for t in fox.animation_data.nla_tracks if not t.mute for s in t.strips]
    start = strip.frame_start
    end = start + (strip.frame_end - start) / strip.repeat
    idle_start, idle_end = rig.animation_data.action.frame_range
    ranges = dict(encounter=(1, 12), idle=(idle_start, idle_end), walk=(start, end),
                  journey=(scene.frame_start, scene.frame_end))
    samples = {name: [a, (a+b)/2, b] for name, (a, b) in ranges.items()}
    rows = []
    for frame in sorted({f for times in samples.values() for f in times} | set(range(1, 13))):
        seek(scene, frame)
        framing = frame_pair(scene.camera, [meshes, other])
        def gaps(indices):
            return {k: round(v[0]*1000, 3) for k, v in contacts(indices, surface).items()}
        mage_gaps, fox_gaps = gaps(mage_feet), gaps(fox_feet)
        # Compare toe direction with the companion, and muzzle with path tangent.
        toes = sum((rig.pose.bones["toes."+side].vector for side in ("l", "r")), Vector())
        heading = fox.pose.bones["b_Head_05"].head - fox.pose.bones["b_Tail01_012"].head
        offset = companion.matrix_world.translation - rig.matrix_world.translation
        mage_error = facing_error(rig.matrix_world.to_3x3() @ toes, offset)
        fox_heading = fox.matrix_world.to_3x3() @ heading
        camera = [round(v, 5) for v in scene.camera.location]
        seek(scene, max(1, frame-1))
        previous = companion.matrix_world.translation.copy()
        seek(scene, min(24, max(2, frame+1)))
        fox_error = facing_error(fox_heading, companion.matrix_world.translation - previous)
        rows.append(dict(frame=frame, camera=camera, **framing, mage_mm=mage_gaps,
                         fox_mm=fox_gaps, mage_to_fox_deg=mage_error, fox_to_path_deg=fox_error))
    path.write_text(json.dumps(dict(samples=samples, measurements=rows), indent=2))
    if len({tuple(r["camera"]) for r in rows}) != 1:
        raise ValueError("Camera changed position")
    for row in rows:
        if (abs(min(row["fox_mm"].values())) > 3
                or max(map(abs, row["mage_mm"].values())) > 3
                or max(row["mage_to_fox_deg"], row["fox_to_path_deg"]) >= 90):
            raise ValueError(f"Pose check failed: {row}")
