import mimetypes
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from fastapi.responses import FileResponse

from app.config import UPLOAD_FOLDER


def save_file(folder: str, data: bytes, extension: str) -> str:
    """
    Sparar en fil under uploads/<folder>/ med ett unikt namn och returnerar
    sökvägen relativt uploads-mappen, så som den lagras i databasen.
    """
    directory = UPLOAD_FOLDER / folder
    directory.mkdir(parents=True, exist_ok=True)

    name = f"{uuid4().hex}{extension.lower()}"
    (directory / name).write_bytes(data)

    return f"{folder}/{name}"


def file_response(relative_path: str | None, download_name: str | None) -> FileResponse:
    if not relative_path:
        raise HTTPException(status_code=404, detail="Originalfilen finns inte.")

    root = UPLOAD_FOLDER.resolve()
    path = (root / relative_path).resolve()

    # Skydd mot sökvägar som pekar utanför uploads-mappen
    if root not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="Originalfilen finns inte.")

    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"

    return FileResponse(
        path,
        media_type=media_type,
        filename=download_name or Path(relative_path).name,
        content_disposition_type="inline",
    )
