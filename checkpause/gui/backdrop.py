import ctypes
import sys

_BACKDROP_MIN_BUILD = 22621
_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_SYSTEMBACKDROP_TYPE = 38
_DWMSBT_ACRYLIC = 3


def _windows_build():
    try:
        return sys.getwindowsversion().build
    except AttributeError:
        return 0


def _set_dwm_attribute(hwnd, attribute, value):
    dwmapi = ctypes.windll.dwmapi
    setter = dwmapi.DwmSetWindowAttribute
    setter.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint,
        ctypes.c_void_p,
        ctypes.c_uint,
    ]
    setter.restype = ctypes.c_long
    data = ctypes.c_int(value)
    result = setter(ctypes.c_void_p(hwnd), attribute, ctypes.byref(data), ctypes.sizeof(data))
    return result == 0


def apply_system_backdrop(hwnd, dark=False):
    if sys.platform != "win32":
        return False
    if _windows_build() < _BACKDROP_MIN_BUILD:
        return False
    try:
        _set_dwm_attribute(hwnd, _DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if dark else 0)
        return _set_dwm_attribute(hwnd, _DWMWA_SYSTEMBACKDROP_TYPE, _DWMSBT_ACRYLIC)
    except (AttributeError, OSError, ctypes.ArgumentError):
        return False
