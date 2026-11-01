import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import FortnoxConnectionDB, UserDB
from app.services.fortnox import FortnoxError, authorize_url, connect, is_configured
from app.services.fortnox_import import run_import

router = APIRouter(
    prefix="/fortnox",
    tags=["Fortnox"],
)


class CallbackRequest(BaseModel):
    code: str
    state: str


def get_connection(db: Session, user_id: int) -> FortnoxConnectionDB | None:
    return db.query(FortnoxConnectionDB).filter(FortnoxConnectionDB.user_id == user_id).first()


def start_import(db: Session, connection: FortnoxConnectionDB, background: BackgroundTasks):
    connection.import_status = "running"
    connection.import_step = "Startar"
    connection.import_error = None
    db.commit()

    background.add_task(run_import, connection.user_id)


@router.get("/status")
def fortnox_status(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    connection = get_connection(db, current_user.id)

    if connection is None:
        return {"configured": is_configured(), "connected": False}

    return {
        "configured": is_configured(),
        "connected": True,
        "company_name": connection.company_name,
        "connected_at": connection.connected_at,
        "import_status": connection.import_status,
        "import_step": connection.import_step,
        "import_result": json.loads(connection.import_result) if connection.import_result else None,
        "import_error": connection.import_error,
        "last_import_at": connection.last_import_at,
    }


@router.get("/authorize")
def fortnox_authorize(current_user: UserDB = Depends(get_current_user)):
    if not is_configured():
        raise HTTPException(
            status_code=400,
            detail="Fortnox-kopplingen är inte konfigurerad på servern än.",
        )

    return {"url": authorize_url(current_user.id)}


@router.post("/callback")
def fortnox_callback(
    request: CallbackRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    try:
        connection = connect(db, current_user.id, request.code, request.state)
    except FortnoxError as error:
        raise HTTPException(status_code=400, detail=str(error))

    # Hämta allt direkt efter att kontot kopplats
    start_import(db, connection, background)

    return {"message": "Fortnox är kopplat. Importen har startat."}


@router.post("/import")
def fortnox_import(
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    connection = get_connection(db, current_user.id)

    if connection is None:
        raise HTTPException(status_code=400, detail="Koppla Fortnox först.")

    if connection.import_status == "running":
        raise HTTPException(status_code=409, detail="En import pågår redan.")

    start_import(db, connection, background)

    return {"message": "Importen har startat."}


@router.delete("/")
def fortnox_disconnect(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    connection = get_connection(db, current_user.id)

    if connection is not None:
        db.delete(connection)
        db.commit()

    return {"message": "Fortnox är frånkopplat. Importerad data finns kvar i Nexvio."}
