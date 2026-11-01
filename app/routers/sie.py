from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import UserDB
from app.services.sie import build_sie

router = APIRouter(
    prefix="/sie",
    tags=["SIE"],
)


@router.get("/export")
def export_sie(
    year: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    if not 2000 <= year <= 2100:
        raise HTTPException(status_code=400, detail="Ogiltigt år.")

    content, count = build_sie(db, current_user, year)

    if count == 0:
        raise HTTPException(
            status_code=404,
            detail=f"Det finns inga bokförda verifikationer för {year}.",
        )

    return Response(
        content=content,
        media_type="text/plain; charset=cp437",
        headers={
            "Content-Disposition": f'attachment; filename="nexvio_{year}.se"',
        },
    )
