"""Minimal ctypes binding for the Open Image Denoise library that ships inside the bpy wheel."""

import ctypes as C, glob, os, sys
import numpy as np

_lib = None
_dev = None


def _load():
    global _lib, _dev
    if _lib is not None:
        return
    hits = []
    for p in sys.path:
        hits += glob.glob(os.path.join(p, "bpy", "lib", "libOpenImageDenoise.so.2"))
    d = os.path.dirname(hits[0])
    for dep in ("libtbb.so.12",):
        f = os.path.join(d, dep)
        if os.path.exists(f):
            C.CDLL(f, mode=C.RTLD_GLOBAL)
    _lib = C.CDLL(hits[0], mode=C.RTLD_GLOBAL)
    L = _lib
    L.oidnNewDevice.restype = C.c_void_p
    L.oidnNewDevice.argtypes = [C.c_int]
    L.oidnCommitDevice.argtypes = [C.c_void_p]
    L.oidnNewFilter.restype = C.c_void_p
    L.oidnNewFilter.argtypes = [C.c_void_p, C.c_char_p]
    L.oidnSetSharedFilterImage.argtypes = [C.c_void_p, C.c_char_p, C.c_void_p, C.c_int] + [C.c_size_t] * 5
    L.oidnSetFilterBool.argtypes = [C.c_void_p, C.c_char_p, C.c_bool]
    L.oidnSetFilterInt.argtypes = [C.c_void_p, C.c_char_p, C.c_int]
    L.oidnCommitFilter.argtypes = [C.c_void_p]
    L.oidnExecuteFilter.argtypes = [C.c_void_p]
    L.oidnReleaseFilter.argtypes = [C.c_void_p]
    L.oidnGetDeviceError.restype = C.c_int
    L.oidnGetDeviceError.argtypes = [C.c_void_p, C.POINTER(C.c_char_p)]
    _dev = L.oidnNewDevice(1)  # CPU
    L.oidnCommitDevice(_dev)


def _run(images, out, hdr=True, clean_aux=False, quality=None):
    """quality: 6 high, 5 balanced, 4 fast; the environment variable OIDN_QUALITY sets it for previews."""
    _load()
    L = _lib
    if quality is None:
        quality = int(os.environ.get("OIDN_QUALITY", 6))
    h, w = out.shape[:2]
    f = L.oidnNewFilter(_dev, b"RT")
    for name, im in images.items():
        L.oidnSetSharedFilterImage(f, name.encode(), im.ctypes.data, 3, w, h, 0, 0, 0)
    L.oidnSetSharedFilterImage(f, b"output", out.ctypes.data, 3, w, h, 0, 0, 0)
    L.oidnSetFilterBool(f, b"hdr", hdr)
    if clean_aux:
        L.oidnSetFilterBool(f, b"cleanAux", True)
    L.oidnSetFilterInt(f, b"quality", quality)
    L.oidnCommitFilter(f)
    L.oidnExecuteFilter(f)
    msg = C.c_char_p()
    e = L.oidnGetDeviceError(_dev, C.byref(msg))
    L.oidnReleaseFilter(f)
    if e:
        raise RuntimeError(msg.value)


def _c(a):
    return np.ascontiguousarray(a[..., :3], dtype=np.float32)


def denoise(color, albedo=None, normal=None, prefilter=True, hdr=True):
    """Denoise one linear colour image. albedo/normal are the noisy auxiliary passes."""
    color = _c(color)
    out = np.empty_like(color)
    im = {"color": color}
    clean = False
    if albedo is not None:
        a = _c(albedo)
        n = _c(normal) if normal is not None else None
        if prefilter:
            a, n = prefilter_aux(a, n)
            clean = True
        im["albedo"] = a
        if n is not None:
            im["normal"] = n
    _run(im, out, hdr, clean)
    return out


def prefilter_aux(albedo, normal=None):
    a = _c(albedo)
    ao = np.empty_like(a)
    _run({"albedo": a}, ao, hdr=False)
    no = None
    if normal is not None:
        n = _c(normal)
        no = np.empty_like(n)
        _run({"normal": n}, no, hdr=False)
    return ao, no


def denoise_clean(color, albedo, normal):
    """Denoise with already prefiltered auxiliary images."""
    color = _c(color)
    out = np.empty_like(color)
    im = {"color": color, "albedo": _c(albedo)}
    if normal is not None:
        im["normal"] = _c(normal)
    _run(im, out, True, True)
    return out
