import hashlib
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.config import STATEMENT_UPLOAD_FOLDER
from app.core.security import get_current_user
from app.database import get_db
from app.models import StatementDB, UserDB
from app.schemas import StatementUploadResponse
from app.services.matching import match_transactions
from app.services.statement_parser import (
    extract_text,
    parse_transactions,
    remove_known,
    save_transactions,
)

MAX_SIZE = 15 * 1024 * 1024

router = APIRouter(
    prefix="/statements",
    tags=["Statements"],
)


@router.post(
    "/upload",
    response_model=StatementUploadResponse,
)
async def upload_statement(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    if file.filename is None:
        raise HTTPException(
            status_code=400,
            detail="Filnamn saknas.",
        )

    file_bytes = await file.read()

    if len(file_bytes) > MAX_SIZE:
        raise HTTPException(status_code=400, detail="Filen är större än 15 MB.")

    if Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="Kontoutdrag måste vara PDF.")

    file_hash = hashlib.sha256(file_bytes).hexdigest()

    existing = (
        db.query(StatementDB)
        .filter(
            StatementDB.file_hash == file_hash,
            StatementDB.user_id == current_user.id,
        )
        .first()
    )

    # En tidigare uppladdning utan rader ska inte hindra ett nytt försök
    if existing and existing.transactions:
        raise HTTPException(
            status_code=409,
            detail="Det här kontoutdraget har redan importerats.",
        )

    if existing:
        db.delete(existing)
        db.commit()

    filename = file.filename
    extension = Path(filename).suffix
    filepath = STATEMENT_UPLOAD_FOLDER / f"{file_hash}{extension}"
    with open(filepath, "wb") as buffer:
        buffer.write(file_bytes)

    text = extract_text(str(filepath))

    transactions = parse_transactions(text)

    if not transactions:
        filepath.unlink(missing_ok=True)

        detail = (
            "Filen innehåller ingen läsbar text. Ladda ner kontoutdraget som PDF från banken, inte som en bild."
            if not text.strip()
            else "Nexvio hittade inga transaktioner i filen. Formatet kan vara ett som inte stöds än."
        )

        raise HTTPException(status_code=400, detail=detail)

    transactions, skipped = remove_known(db, current_user.id, transactions)

    if not transactions:
        filepath.unlink(missing_ok=True)

        raise HTTPException(
            status_code=409,
            detail=f"Alla {skipped} transaktioner i filen finns redan sedan tidigare.",
        )

    statement = StatementDB(
        user_id=current_user.id,
        filename=filename,
        file_hash=file_hash,
    )

    db.add(statement)
    db.commit()
    db.refresh(statement)

    save_transactions(
        db=db,
        statement_id=statement.id,
        transactions=transactions,
    )

    matches = match_transactions(db, current_user.id)

    return StatementUploadResponse(
        id=int(statement.id),
        filename=filename,
        message=(
            f"Kontoutdrag uppladdat: {len(transactions)} nya transaktioner, "
            f"{matches} matchade mot underlag."
            + (f" {skipped} fanns redan och hoppades över." if skipped else "")
        ),
    )
