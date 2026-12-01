"""Serviços do domínio de verbas indenizatórias.

Este pacote agrupa serviços e utilitários para geração, anexação e manipulação de documentos e operações de verbas indenizatórias.
"""

from .documentos import (  # noqa: F401
    gerar_e_anexar_pcd_diaria,
    gerar_e_anexar_recibo_auxilio,
    gerar_e_anexar_recibo_jeton,
    gerar_e_anexar_recibo_reembolso,
)
from .prestacao import (  # noqa: F401
    aceitar_prestacao,
    encerrar_prestacao,
    obter_ou_criar_prestacao,
    registrar_comprovante,
)
from .processo_integration import criar_processo_e_vincular_verbas  # noqa: F401
from .vinculos_diaria import (  # noqa: F401
    desvincular_diaria_do_processo,
    vincular_diaria_em_processo_existente,
)


