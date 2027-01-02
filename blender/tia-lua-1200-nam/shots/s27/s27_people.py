"""Two foreground plates. A tight crop holds enough samples for the fingers on the way out."""
import numpy as np
from kits.world import people

GRIP = np.array([.055, .05, .90])


def child(scene):
    from realkit import bl
    mesh, = people.figures(["child"])
    ob = bl.obj("watching", mesh)
    ob.location = (-.31, -.54, -.096)
    ob.rotation_euler.z = np.radians(-46)
    ob.scale = (1.04, 1.04, .94)


def adult(scene):
    from realkit import bl, geo
    from realkit.people import body, rig

    # The thumb comes over the wire. The other three fingers curl loosely towards the palm.
    v = body.shape(age=.93, stature=1.70)
    sk = rig.Skeleton(v)
    bends = ((11, 19, 18), (47, 49, 28), (43, 60, 32), (35, 58, 32), (29, 52, 34), .55)
    turn = np.tile(np.eye(3), (sk.n, 1, 1))
    for bone, rot in rig.hand_rotations(sk, "r", bends).items():
        turn[sk.index[bone]] = rot
    joints = sk.fk(sk.H[0], turn)
    posed = rig.Skin(v, sk.weights).at(*sk.transforms(joints, turn))
    basis = np.array([[0, -1, 0], [0, 0, -1], [1, 0, 0]])
    wrist = GRIP - basis @ [.026, .085, .058]
    points = (posed - sk["hand_r"]) @ sk.palm["r"] @ basis.T + wrist
    faces = body.base()["F"]["body"]
    arm = np.linalg.norm(v - sk["hand_r"], axis=1) < .22
    faces = faces[arm[faces].all(axis=1)]
    ids, quad = np.unique(faces, return_inverse=True)

    def skin(n):
        pores = n.noise(n.geo(), 520, 4)
        n.out(n.principled(Base_Color=(.49, .235, .132, 1), Roughness=.47, Subsurface_Weight=.36,
                           Subsurface_Scale=.005, Normal=n.bump(pores, .27, .00032)))
    me = bl.mesh_from_arrays("hand", points[ids], np.empty((0, 3), int), quad.reshape(-1, 4), mats=[bl.material("skin", skin)])
    hand = bl.obj("pinch", me)
    hand.modifiers.new("knuckles", "SUBSURF").render_levels = 2

    g = geo.Geo()
    path = [wrist + [.038, 0, 0], wrist + [.048, 0, 0], [.32, .12, .875], [.43, .15, .86],
            [.47, .12, .86], [.56, .097, .94], [.69, .086, .976]]
    u = np.linspace(0, 1, 72)
    seam = np.linspace(0, 2*np.pi, 64, endpoint=False)
    folds = 1 + .058*np.sin(7*seam + 13*u[:, None]) + .04*np.sin(46*u[:, None] + 2*np.sin(3*seam))
    g.add(*geo.tube(geo.catmull(np.array(path), len(u)), np.interp(u, [0, .02, .4, 1], [.045, .051, .065, .083]), 64, prof=folds))
    cotton = bl.material("indigo", lambda n: n.out(n.principled(Base_Color=(.067, .078, .097, 1), Roughness=.87)))
    bl.obj("sleeve", bl.mesh("sleeve", g, [cotton]))
    mesh, = people.figures(["watch3"])
    # Replace the near arm with the posed sleeve. Bend the neck towards the spark.
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    old = [v for v in bm.verts if v.co.x < -.157 and v.co.z < 1.305]
    bmesh.ops.delete(bm, geom=old, context="VERTS")
    for vert in bm.verts:
        x, y, z = vert.co
        pitch = -.89 * np.clip((z - 1.33) / .105, 0, 1)
        vert.co.y = y*np.cos(pitch) - (z-1.37)*np.sin(pitch)
        vert.co.z = 1.37 + y*np.sin(pitch) + (z-1.37)*np.cos(pitch)
    bm.to_mesh(mesh)
    bm.free()
    ob = bl.obj("grandfather", mesh)
    ob.rotation_euler.z = np.radians(104)
    ob.location = (.67, .26, -.344)
    knees = geo.Geo()
    for y in [.22, .39]:
        knees.add(*geo.tube([[.27, y, -.1], [.31, y, .352], [.345, y, .395], [.415, y, .39], [.66, y, .35]], [.056, .07, .077, .085, .104], n=36))
    bl.obj("seated", bl.mesh("trousers", knees, [cotton]))
