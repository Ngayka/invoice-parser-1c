from fastapi import APIRouter, UploadFile, HTTPException
import re
from urllib.parse import quote

from fastapi.responses import Response
from app.schemas.invoice import InvoiceData
from app.services.invoice_service import InvoiceService


router = APIRouter()

invoice_service = InvoiceService()


@router.post("/parse", response_model=InvoiceData)
async def parse_invoice(file: UploadFile):

    content = await file.read()

    return invoice_service.parse_pdf(content)


@router.post("/parse-and-save")
async def parse_and_save(file: UploadFile):
    try:
        content = await file.read()
        invoice = invoice_service.parse_pdf(content)

        safe_number = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", invoice.number)
        filename = f"{safe_number}_{invoice.date}.json"

        return Response(
            content=invoice.model_dump_json(indent=4).encode("utf-8"),
            media_type="application/json",
            headers={
                "Content-Disposition": (
                    "attachment; filename=\"invoice.json\"; "
                    f"filename*=UTF-8''{quote(filename, safe='')}"
                ),
            },
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Не вдалося обробити рахунок: {error}",
        ) from error