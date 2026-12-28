import ctypes


class UnicodeString(ctypes.Structure):
    """UNICODE_STRING. Length counts bytes."""

    _fields_ = [
        ("Length", ctypes.c_uint16),
        ("MaximumLength", ctypes.c_uint16),
        ("Buffer", ctypes.c_void_p),
    ]
