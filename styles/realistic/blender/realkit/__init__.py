"""realkit: the reusable part of the REALISTIC style. Blender (bpy) for solid things, own C++ for sky, fire, smoke and finishing."""


def __getattr__(name):
    if name == "Scene":
        from .scene import Scene

        return Scene
    raise AttributeError(name)
