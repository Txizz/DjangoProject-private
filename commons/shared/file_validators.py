"""Validadores compartilhados de arquivo para os apps de domínio."""

import magic
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
}


def validar_arquivo_seguro(file):
    """
    Valida o tipo real do arquivo enviado com base em magic bytes.

    Aceita apenas arquivos PDF, JPEG e PNG. Lança ``ValidationError`` quando
    o MIME detectado não estiver na lista permitida ou quando a validação não
    puder ser executada.
    """
    if not file:
        return

    _validar_tamanho_upload(file)

    try:
        mime_type = magic.from_buffer(file.read(2048), mime=True)
        file.seek(0)
    except (magic.MagicException, OSError, TypeError, ValueError):
        raise ValidationError(
            "Não foi possível verificar o tipo do arquivo. "
            "Certifique-se de que o arquivo não está corrompido."
        )

    if mime_type not in ALLOWED_MIME_TYPES:
        raise ValidationError(
            f"Formato de arquivo não permitido ou aparenta estar corrompido/adulterado "
            f"(tipo detectado: {mime_type}). "
            f"Apenas PDF, JPEG e PNG são aceitos."
        )

    if mime_type == "application/pdf":
        _validar_estrutura_pdf(file)


def _validar_tamanho_upload(file):
    """Recusa uploads novos acima de ``MAX_UPLOAD_SIZE_MB`` (padrão 25 MB).

    Arquivos já gravados não são revalidados, para não travar a edição de
    registros antigos.
    """
    novo = isinstance(file, UploadedFile) or getattr(file, "_committed", True) is False
    if not novo:
        return
    limite_mb = getattr(settings, "MAX_UPLOAD_SIZE_MB", 25)
    tamanho = getattr(file, "size", None) or 0
    if tamanho > limite_mb * 1024 * 1024:
        raise ValidationError(f"Arquivo muito grande ({tamanho / 1024 / 1024:.1f} MB). O limite é {limite_mb} MB.")


def _validar_estrutura_pdf(file):
    """Abre o PDF para garantir que ele poderá ser lido e mesclado depois."""
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        file.seek(0)
        paginas = len(PdfReader(file).pages)
    except (PyPdfError, OSError, ValueError, TypeError, KeyError, AttributeError):
        paginas = 0
    finally:
        file.seek(0)

    if not paginas:
        raise ValidationError(
            "O PDF enviado está corrompido ou não pôde ser lido. Gere o arquivo novamente e tente outra vez."
        )


__all__ = ["ALLOWED_MIME_TYPES", "validar_arquivo_seguro"]
