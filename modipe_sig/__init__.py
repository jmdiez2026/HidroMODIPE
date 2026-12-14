"""MODIPÉ-SIG: independent implementation; QGIS imports are lazy."""
def classFactory(iface):
    from .plugin import ModipePlugin
    return ModipePlugin(iface)
