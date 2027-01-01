"""Two foreground plates. A tight crop holds enough samples for the fingers on the way out."""
import numpy as np
from kits.world import people

GRIP = np.array([.055, .05, .90])


def child(scene):
    from realkit import bl
    mesh, = people.figures(["child"])
    ob = bl.obj("watching", mesh)
    ob.location = (-.325, -.54, -.12)
    ob.rotation_euler.z = np.radians(-34)
    ob.scale = (.97, .97, .97)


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
            [.47, .17, .87], [.53, .22, .99], [.61, .24, 1.085]]
    u = np.linspace(0, 1, 72)
    seam = np.linspace(0, 2*np.pi, 64, endpoint=False)
    folds = 1 + .058*np.sin(7*seam + 13*u[:, None]) + .04*np.sin(46*u[:, None] + 2*np.sin(3*seam))
    g.add(*geo.tube(geo.catmull(np.array(path), len(u)), np.interp(u, [0, .02, .4, 1], [.045, .051, .065, .083]), 64, prof=folds))
    cotton = bl.material("indigo", lambda n: n.out(n.principled(Base_Color=(.067, .078, .097, 1), Roughness=.87)))
    bl.obj("sleeve", bl.mesh("sleeve", g, [cotton]))
    mesh, = people.figures(["watch3"])
    ob = bl.obj("grandfather", mesh)
    ob.rotation_euler.z = np.radians(72)
    ob.location = (.67, .29, -.40)
