# Petit remplaçant de « typing_extensions » pour pypdf avec un Python plus ancien que 3.11
# (seuls les noms utilisés par pypdf ; ils ne servent qu'aux annotations de type).
import typing


class _Generique:
    def __class_getitem__(cls, item):
        return typing.Any


Self = getattr(typing, "Self", typing.Any)
TypeGuard = getattr(typing, "TypeGuard", _Generique)
TypeAlias = getattr(typing, "TypeAlias", typing.Any)
