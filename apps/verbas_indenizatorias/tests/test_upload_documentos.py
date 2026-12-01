"""Testes da validação de uploads de documentos de verbas."""

from django.core.files.uploadedfile import SimpleUploadedFile

from apps.verbas_indenizatorias.views.shared.documents import _validar_upload_documento

PDF_MINIMO = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def test_aceita_pdf_real():
    arquivo = SimpleUploadedFile("nota.pdf", PDF_MINIMO, content_type="application/pdf")
    assert _validar_upload_documento(arquivo, "1") is None


def test_rejeita_html_disfarcado_de_pdf():
    arquivo = SimpleUploadedFile(
        "nota.pdf", b"<html><script>alert(1)</script></html>", content_type="application/pdf"
    )
    erro = _validar_upload_documento(arquivo, "1")
    assert erro is not None
    assert "não permitido" in erro


def test_rejeita_extensao_nao_permitida():
    arquivo = SimpleUploadedFile("planilha.xlsx", b"PK\x03\x04", content_type="application/octet-stream")
    assert "Formato de arquivo não permitido" in _validar_upload_documento(arquivo, "1")
