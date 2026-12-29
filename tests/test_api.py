from datetime import date
from decimal import Decimal
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes import invoice_service
from app.schemas.invoice import (
    InvoiceData,
    InvoiceItem,
    SupplierRaw,
)


client = TestClient(app)

PARSE_AND_SAVE_URL = "/api/invoices/parse-and-save"


@pytest.fixture
def sample_invoice():
    return InvoiceData(
        number="РН/123",
        date=date(2026, 12, 25),
        supplier=SupplierRaw(
            name="Тестовий постачальник",
            tax_code="12345678",
        ),
        items=[
            InvoiceItem(
                name="Тестовий товар",
                product_code="TEST-001",
                unit="шт",
                quantity=Decimal("2"),
                source_price=Decimal("100.00"),
                source_total=Decimal("200.00"),
            )
        ],
        vat_mode="none",
        total_gross=Decimal("200.00"),
    )


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_parse_and_save_download(monkeypatch, sample_invoice):
    def mock_parse_pdf(content):
        assert content == b"test pdf content"
        return sample_invoice

    def mock_save_json(*args, **kwargs):
        pytest.fail("JSON must not be saved on the server")

    monkeypatch.setattr(
        invoice_service,
        "parse_pdf",
        mock_parse_pdf,
    )
    monkeypatch.setattr(
        invoice_service,
        "save_json",
        mock_save_json,
    )

    response = client.post(
        PARSE_AND_SAVE_URL,
        files={
            "file": (
                "test.pdf",
                b"test pdf content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.headers["content-disposition"].startswith(
        "attachment;"
    )
    assert response.json() == sample_invoice.model_dump(
        mode="json"
    )


def test_download_filename(monkeypatch, sample_invoice):
    monkeypatch.setattr(
        invoice_service,
        "parse_pdf",
        lambda content: sample_invoice,
    )

    response = client.post(
        PARSE_AND_SAVE_URL,
        files={
            "file": (
                "test.pdf",
                b"test pdf content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200

    disposition = response.headers["content-disposition"]

    assert "filename*=UTF-8''" in disposition

    encoded_filename = disposition.split(
        "filename*=UTF-8''", 1
    )[1]

    filename = unquote(encoded_filename)

    assert filename == "РН_123_2026-12-25.json"


def test_parse_and_save_error(monkeypatch):
    def mock_parse_pdf(content):
        raise ValueError("Invalid PDF")

    monkeypatch.setattr(
        invoice_service,
        "parse_pdf",
        mock_parse_pdf,
    )

    response = client.post(
        PARSE_AND_SAVE_URL,
        files={
            "file": (
                "invalid.pdf",
                b"invalid content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 500
    assert "detail" in response.json()