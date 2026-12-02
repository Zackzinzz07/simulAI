"""Estilos universais e compatibilidade com bancas examinadoras."""

from .aocp import EstiloAOCP
from .base import BaseBancaStyle
from .cebraspe import EstiloCebraspe
from .cesgranrio import EstiloCesgranrio
from .consulplan import EstiloConsulplan
from .fgv import EstiloFGV
from .iades import EstiloIADES
from .ibade import EstiloIBADE
from .ibfc import EstiloIBFC
from .universal import EstiloCertoErrado, EstiloMultiplaEscolha, EstiloUniversal

__all__ = [
    "BaseBancaStyle",
    "EstiloUniversal",
    "EstiloMultiplaEscolha",
    "EstiloCertoErrado",
    "EstiloCebraspe",
    "EstiloCesgranrio",
    "EstiloConsulplan",
    "EstiloIADES",
    "EstiloIBADE",
    "EstiloIBFC",
    "EstiloFGV",
    "EstiloAOCP",
]
