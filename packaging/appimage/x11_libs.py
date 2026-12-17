#  -- py-slowdown: the X11 libraries Qt needs, for systems without them --
#
#  (Va al final del sitecustomize.py del Python de la AppImage: véase
#  tools/bundle-appimage.py.  El .run y el .deb, hechos de la AppImage, lo
#  llevan también.)
#
#  Desde la 6.5, el complemento de X11 de Qt pide libxcb-cursor y otras de
#  la familia xcb-util, y libxkbcommon-x11; un Ubuntu recién instalado no
#  las tiene, y entonces la ventana no se abre ("no Qt platform plugin
#  could be initialized").  La AppImage las lleva, de Debian 10, en
#  opt/x11-libs, y esto las carga al arrancar Python, antes de que se
#  importe Qt: cada una del sistema si la tiene, y si no, de esa carpeta.
#  Sin LD_LIBRARY_PATH, que pasaría a los programas que py-slowdown abre y
#  pondría estas copias viejas por delante de las del sistema.
#
#  libxkbcommon y libxkbcommon-x11 van juntas: la segunda usa por dentro
#  la primera, y deben ser de la misma versión (la x11 de Debian 10 junto
#  a la libxkbcommon de un Ubuntu 22.04 hace caer a Qt).  Si el sistema no
#  tiene la x11, se cargan las dos nuestras, antes de que QtGui cargue la
#  libxkbcommon del sistema.


def _py_slowdown_x11_libs(folder=None):
    """Loads the bundled libraries that the system lacks, from FOLDER:
    $PY_SLOWDOWN_X11_LIBS, or else opt/x11-libs beside this Python."""
    import ctypes
    import os
    if folder is None:
        folder = os.environ.get('PY_SLOWDOWN_X11_LIBS')
    if folder is None:
        #  este archivo está en opt/python3.X/lib/python3.X/site-packages
        here = os.path.dirname(os.path.abspath(__file__))
        folder = os.path.join(here, '..', '..', '..', '..', 'x11-libs')
    if not os.path.isdir(folder):
        return []
    loaded = globals().setdefault('_py_slowdown_x11_loaded', [])
    taken = []

    def system(name):
        try:
            loaded.append(ctypes.CDLL(name, mode=ctypes.RTLD_GLOBAL))
            return True
        except OSError:
            return False

    def ours(name):
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            return False
        try:
            loaded.append(ctypes.CDLL(path, mode=ctypes.RTLD_GLOBAL))
        except OSError:
            return False                # (Qt says later what is missing)
        taken.append(name)
        return True

    #  Each one after those it uses itself: the loader then finds them
    #  already loaded, by their soname
    for name in ('libxcb-util.so.0',    # (libxcb-image de Debian 10 la usa)
                 'libxcb-util.so.1',
                 'libxcb-render-util.so.0',
                 'libxcb-image.so.0',
                 'libxcb-cursor.so.0',
                 'libxcb-icccm.so.4',
                 'libxcb-keysyms.so.1',
                 'libxcb-xkb.so.1'):
        system(name) or ours(name)
    #  la pareja de xkbcommon: las dos del sistema, o las dos nuestras
    if not system('libxkbcommon-x11.so.0'):
        ours('libxkbcommon.so.0') and ours('libxkbcommon-x11.so.0')
    return taken


try:
    _py_slowdown_x11_libs()
except Exception:                       # (it never stops the start)
    pass
