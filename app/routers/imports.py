from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import UserDB
from app.services.sie_import import SieError, import_sie

router = APIRouter(
    prefix="/import",
    tags=["Import"],
)

MAX_SIZE = 50 * 1024 * 1024


@router.post("/sie")
async def upload_sie(
    file: UploadFile = File(...),
    dry_run: bool = Form(True),
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    """
    Läser en SIE 4-fil. Med dry_run (standard) visas bara vad som skulle
    importeras; med dry_run=false sparas allt.
    """
    data = await file.read()

    if len(data) > MAX_SIZE:
        raise HTTPException(status_code=400, detail="Filen är större än 50 MB.")

    try:
        return import_sie(db, current_user.id, data, dry_run=dry_run)
    except SieError as error:
        raise HTTPException(status_code=400, detail=str(error))
