"""Icône de DF artisan dans la zone de notification de Windows (près de l'heure), sans module à installer.
Clic droit : Ouvrir / Quitter ; double-clic : ouvrir la page. Ne fait rien hors de Windows."""

import os
import threading

_ETAT = {"hwnd": None, "nid": None}


def demarrer(titre, ouvrir, quitter, icone=None):
    """Lance l'icône dans son propre fil (thread). ouvrir() et quitter() sont appelés depuis ce fil."""
    if os.name != "nt":
        return
    threading.Thread(target=_boucle, args=(titre, ouvrir, quitter, icone), daemon=True).start()


def retirer():
    """Retire l'icône (avant l'arrêt du logiciel : sinon elle reste affichée jusqu'au survol)."""
    if os.name != "nt" or not _ETAT["nid"]:
        return
    try:
        import ctypes

        ctypes.windll.shell32.Shell_NotifyIconW(2, ctypes.byref(_ETAT["nid"]))  # NIM_DELETE
    except Exception:
        pass
    _ETAT["nid"] = None


def _boucle(titre, ouvrir, quitter, icone):
    try:
        import ctypes
        from ctypes import wintypes as W

        u32, s32, k32 = ctypes.windll.user32, ctypes.windll.shell32, ctypes.windll.kernel32
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [
                ("style", W.UINT),
                ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", W.HINSTANCE),
                ("hIcon", W.HICON),
                ("hCursor", W.HANDLE),
                ("hbrBackground", W.HBRUSH),
                ("lpszMenuName", W.LPCWSTR),
                ("lpszClassName", W.LPCWSTR),
            ]

        class NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [
                ("cbSize", W.DWORD),
                ("hWnd", W.HWND),
                ("uID", W.UINT),
                ("uFlags", W.UINT),
                ("uCallbackMessage", W.UINT),
                ("hIcon", W.HICON),
                ("szTip", W.WCHAR * 128),
                ("dwState", W.DWORD),
                ("dwStateMask", W.DWORD),
                ("szInfo", W.WCHAR * 256),
                ("uVersion", W.UINT),
                ("szInfoTitle", W.WCHAR * 64),
                ("dwInfoFlags", W.DWORD),
            ]

        u32.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        u32.DefWindowProcW.restype = LRESULT
        u32.CreateWindowExW.argtypes = [
            W.DWORD,
            W.LPCWSTR,
            W.LPCWSTR,
            W.DWORD,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            W.HWND,
            W.HMENU,
            W.HINSTANCE,
            W.LPVOID,
        ]
        u32.CreateWindowExW.restype = W.HWND
        u32.LoadImageW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT]
        u32.LoadImageW.restype = W.HANDLE
        u32.LoadIconW.argtypes = [W.HINSTANCE, W.LPVOID]
        u32.LoadIconW.restype = W.HICON
        u32.CreatePopupMenu.restype = W.HMENU
        u32.AppendMenuW.argtypes = [W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR]
        u32.TrackPopupMenu.argtypes = [W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.LPVOID]
        u32.SetForegroundWindow.argtypes = [W.HWND]
        u32.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        u32.DestroyMenu.argtypes = [W.HMENU]
        k32.GetModuleHandleW.restype = W.HMODULE
        s32.Shell_NotifyIconW.argtypes = [W.DWORD, ctypes.c_void_p]

        WM_APP_ICONE = 0x8000 + 1
        WM_LBUTTONDBLCLK, WM_RBUTTONUP, WM_DESTROY = 0x0203, 0x0205, 0x0002
        CMD_OUVRIR, CMD_QUITTER = 1, 2
        taskbar = u32.RegisterWindowMessageW("TaskbarCreated")  # explorateur relancé : on remet l'icône

        def ajouter():
            s32.Shell_NotifyIconW(0, ctypes.byref(nid))  # NIM_ADD

        def proc(hwnd, msg, wp, lp):
            try:
                if msg == WM_APP_ICONE:
                    if lp == WM_LBUTTONDBLCLK:
                        ouvrir()
                    elif lp == WM_RBUTTONUP:
                        menu = u32.CreatePopupMenu()
                        u32.AppendMenuW(menu, 0, CMD_OUVRIR, "Ouvrir DF artisan")
                        u32.AppendMenuW(menu, 0x800, 0, None)  # séparateur
                        u32.AppendMenuW(menu, 0, CMD_QUITTER, "Quitter DF artisan")
                        pt = W.POINT()
                        u32.GetCursorPos(ctypes.byref(pt))
                        u32.SetForegroundWindow(hwnd)
                        cmd = u32.TrackPopupMenu(
                            menu, 0x0100 | 0x0020, pt.x, pt.y, 0, hwnd, None
                        )  # TPM_RETURNCMD | TPM_BOTTOMALIGN
                        u32.PostMessageW(hwnd, 0, 0, 0)
                        u32.DestroyMenu(menu)
                        if cmd == CMD_OUVRIR:
                            ouvrir()
                        elif cmd == CMD_QUITTER:
                            retirer()
                            quitter()
                    return 0
                if msg == taskbar and _ETAT["nid"]:
                    ajouter()
                    return 0
                if msg == WM_DESTROY:
                    retirer()
                    u32.PostQuitMessage(0)
                    return 0
            except Exception:
                pass
            return u32.DefWindowProcW(hwnd, msg, wp, lp)

        rappel = WNDPROC(proc)
        _ETAT["rappel"] = rappel  # (garder une référence : sinon le rappel est libéré)
        hinst = k32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.lpfnWndProc = rappel
        wc.hInstance = hinst
        wc.lpszClassName = "DFartisanZoneNotif"
        u32.RegisterClassW(ctypes.byref(wc))
        hwnd = u32.CreateWindowExW(0, wc.lpszClassName, titre, 0, 0, 0, 0, 0, None, None, hinst, None)
        _ETAT["hwnd"] = hwnd
        hicon = None
        if icone and os.path.exists(icone):
            hicon = u32.LoadImageW(None, icone, 1, 16, 16, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
        if not hicon:
            hicon = u32.LoadIconW(None, ctypes.c_void_p(32512))  # IDI_APPLICATION
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = hwnd
        nid.uID = 1
        nid.uFlags = 0x1 | 0x2 | 0x4  # NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_APP_ICONE
        nid.hIcon = hicon
        nid.szTip = titre[:127]
        _ETAT["nid"] = nid
        ajouter()
        msg = W.MSG()
        while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u32.TranslateMessage(ctypes.byref(msg))
            u32.DispatchMessageW(ctypes.byref(msg))
    except Exception:
        pass
