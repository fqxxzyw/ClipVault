"""Current-user Windows DPAPI. No shared key and no plaintext fallback."""

import ctypes
import sys


class PasswordError(Exception):
    """Never include the address, OS diagnostics, or secret in the UI."""


def available() -> bool:
    return sys.platform == "win32"


class _Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]


def _dpapi(data: bytes, address: str, *, decrypt: bool) -> bytes:
    if not available() or not address or not data:
        raise PasswordError
    # Public context binds a protected value to the exact address displayed at copy time.
    context = b"ClipVault/email/v1\0" + address.encode("utf-8")
    source = ctypes.create_string_buffer(data)
    entropy = ctypes.create_string_buffer(context)
    incoming = _Blob(len(data), ctypes.addressof(source))
    extra = _Blob(len(context), ctypes.addressof(entropy))
    outgoing = _Blob()
    try:
        api = ctypes.WinDLL("crypt32")
        release = ctypes.WinDLL("kernel32").LocalFree
        release.argtypes = [ctypes.c_void_p]
        release.restype = ctypes.c_void_p
        transform = api.CryptUnprotectData if decrypt else api.CryptProtectData
        transform.argtypes = [
            ctypes.POINTER(_Blob),
            ctypes.c_void_p,
            ctypes.POINTER(_Blob),
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.POINTER(_Blob),
        ]
        transform.restype = ctypes.c_int
        # CRYPTPROTECT_UI_FORBIDDEN only. Never use CRYPTPROTECT_LOCAL_MACHINE.
        if not transform(
            ctypes.byref(incoming), None, ctypes.byref(extra), None, None, 1, ctypes.byref(outgoing)
        ):
            raise PasswordError
        try:
            return ctypes.string_at(outgoing.data, outgoing.size)
        finally:
            if decrypt:
                ctypes.memset(outgoing.data, 0, outgoing.size)
            release(outgoing.data)
    except (OSError, AttributeError, ctypes.ArgumentError):
        raise PasswordError from None
    finally:
        ctypes.memset(source, 0, len(data))


def protect(password: str, address: str) -> bytes:
    if any(c in password for c in "\0\r\n"):
        raise PasswordError
    try:
        return _dpapi(password.encode("utf-8"), address, decrypt=False)
    except UnicodeError:
        raise PasswordError from None


def unprotect(protected: bytes, address: str) -> str:
    try:
        password = _dpapi(protected, address, decrypt=True).decode("utf-8")
    except UnicodeError:
        raise PasswordError from None
    if not password or any(c in password for c in "\0\r\n"):
        raise PasswordError
    return password
