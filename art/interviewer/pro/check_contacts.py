"""Hand contact check for every pose of CuePro.blend: do the hands sink into the body, the other hand or the
clipboard, and do they float where they are meant to touch?

  blender -b art/interviewer/pro/CuePro.blend --python art/interviewer/pro/check_contacts.py -- [--shots DIR]

For each pose it samples the range, deforms the mesh and measures every hand vertex against
  body   torso, head and legs (vertices no arm bone moves)
  hand   the other hand and forearm
  board  the clipboard, while it is shown
A negative distance is penetration. Prints the worst case per pose in millimetres and exits 1 when a hand sinks
deeper than SINK anywhere, or is further than FLOAT from the thing it is posed to touch.
--shots DIR also writes a close-up of each pose at its worst frame.
"""
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SHOTS = ARGS[ARGS.index('--shots') + 1] if '--shots' in ARGS else None
RANGES = [(1, 96, 'listen'), (98, 144, 'speak'), (244, 48, 'invite'), (294, 180, 'focus'), (476, 118, 'fold'),
          (596, 144, 'explain'), (742, 144, 'lean'), (888, 132, 'consider'), (1022, 108, 'yawn'),
          (1132, 144, 'stretch'), (1278, 58, 'offer'), (1338, 94, 'attend'), (1434, 96, 'pinpoint'),
          (1532, 108, 'applaud')]
UNIT = 3.5 / 1000          # stage units per millimetre
SINK = 6                   # mm a hand may sink into cloth or skin before it reads as clipping
FLOAT = 14                 # mm of air allowed at a contact
# pose -> what each hand is meant to touch at the middle of the range (L = her left, the leading hand)
TOUCH = {'listen': {'L': 'hand', 'R': 'body'}, 'lean': {'L': 'hand', 'R': 'body'}, 'focus': {'L': 'hand'},
         'fold': {'L': 'hand', 'R': 'body'}, 'consider': {'L': 'body', 'R': 'board'}}

scene = bpy.context.scene
body = bpy.data.objects['Body']
board = bpy.data.objects['Clipboard']
names = [g.name for g in body.vertex_groups]
ARM = ('_Upperarm', '_Forearm', '_Hand', '_Fingers', '_Fingers2', '_Thumb', '_Clavicle')
HAND = ('_Hand', '_Fingers', '_Fingers2', '_Thumb')
weight = lambda v, side, parts: sum(g.weight for g in v.groups if names[g.group][0] == side and names[g.group][1:] in parts)
hand_verts = {s: [v.index for v in body.data.vertices if weight(v, s, HAND) > .6] for s in 'LR'}
lower_verts = {s: {v.index for v in body.data.vertices if weight(v, s, HAND + ('_Forearm',)) > .6} for s in 'LR'}
torso = {v.index for v in body.data.vertices if weight(v, 'L', ARM) + weight(v, 'R', ARM) < .05}
polygons = [tuple(p.vertices) for p in body.data.polygons]


def tree(points, keep):
    faces = [f for f in polygons if all(i in keep for i in f)]
    return BVHTree.FromPolygons(points, faces)


RAYS = [Vector(d).normalized() for d in ((1, .13, .07), (-1, .11, -.09), (.08, .12, 1), (.1, 1, .06), (-.07, -1, .11))]


def crossings(bvh, point, way):
    count, at = 0, point
    for _ in range(40):
        hit = bvh.ray_cast(at, way)[0]
        if hit is None:
            break
        count += 1
        at = hit + way * 1e-4
    return count


def signed(bvh, point):
    """Distance to the surface, negative inside it. The surfaces are open where arms and legs are cut away, so
    inside means most of five rays cross the surface an odd number of times."""
    at, _, _, distance = bvh.find_nearest(point)
    if at is None:
        return 1e9
    inside = distance < 60 * UNIT and sum(crossings(bvh, point, way) % 2 for way in RAYS) >= 4
    return -distance if inside else distance


def measure():
    graph = bpy.context.evaluated_depsgraph_get()
    mesh = body.evaluated_get(graph).data
    world = body.matrix_world
    points = [world @ v.co for v in mesh.vertices]
    trees = {'body': tree(points, torso), 'L': tree(points, lower_verts['L']), 'R': tree(points, lower_verts['R'])}
    shown = board.matrix_world.to_scale()[0] > .5 * 3.5 * .01
    if shown:
        board_mesh = board.evaluated_get(graph).data
        trees['board'] = BVHTree.FromPolygons([board.matrix_world @ v.co for v in board_mesh.vertices],
                                              [tuple(p.vertices) for p in board_mesh.polygons])
    result = {}
    for s, other in (('L', 'R'), ('R', 'L')):
        for what, bvh in (('body', trees['body']), ('hand', trees[other]), ('board', trees.get('board'))):
            if bvh:
                result[s, what] = min(signed(bvh, points[i]) for i in hand_verts[s]) / UNIT
    return result


def close_up(mode, frame, focus):
    scene.frame_set(frame)
    cam = scene.camera
    if cam is None:
        cam = scene.camera = bpy.data.objects.new('Close', bpy.data.cameras.new('Close'))
        scene.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale = 'ORTHO', 1.9
    for tag, offset in (('front', Vector((0, -6, 0))), ('side', Vector((5, -3, 1.2)))):
        cam.location = focus + offset
        cam.rotation_euler = (focus - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = f'{SHOTS}/{mode}_{tag}.png'
        bpy.ops.render.render(write_still=True)


if SHOTS:
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.film_transparent = False
    scene.render.resolution_x, scene.render.resolution_y = 520, 480
failed = []
for first, count, mode in RANGES:
    worst, gaps, worst_frame, at_frame = {}, {}, first + count // 2, {}
    for step in range(0, count + 1, 6):
        scene.frame_set(first + step)
        for key, value in measure().items():
            if value < worst.get(key, 1e9):
                worst[key] = value
                at_frame[key] = first + step
                if value < 0 and value == min(worst.values()):
                    worst_frame = first + step
        if abs(step - count / 2) <= 6:                       # contacts are judged at the middle of the pose
            for key, value in measure().items():
                gaps[key] = min(gaps.get(key, 1e9), value)
    line = [f'{mode:9}']
    for s in 'LR':
        for what in ('body', 'hand', 'board'):
            if (s, what) in worst:
                line.append(f'{s}-{what} {worst[s, what]:6.1f}@{at_frame[s, what]}')
                if worst[s, what] < -SINK:
                    failed.append(f'{mode}: {s} hand sinks {-worst[s, what]:.0f} mm into the {what}')
        want = TOUCH.get(mode, {}).get(s)
        if want and gaps.get((s, want), 0) > FLOAT:
            failed.append(f'{mode}: {s} hand floats {gaps[s, want]:.0f} mm off the {want}')
    print('CONTACT', '  '.join(line))
    if SHOTS:
        scene.frame_set(worst_frame)
        graph = bpy.context.evaluated_depsgraph_get()
        mesh = body.evaluated_get(graph).data
        centre = sum((body.matrix_world @ mesh.vertices[i].co for s in 'LR' for i in hand_verts[s][::40]), Vector())
        centre /= len(hand_verts['L'][::40]) + len(hand_verts['R'][::40])
        close_up(mode, worst_frame, centre)
for line in failed:
    print('CONTACT_FAIL', line)
print('CONTACT_OK' if not failed else f'CONTACT_FAILED {len(failed)}')
sys.exit(1 if failed else 0)
