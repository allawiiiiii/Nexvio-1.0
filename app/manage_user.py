"""
Skapar ett konto eller byter lösenord från serverns kommandorad. Behövs när
registreringen är stängd och tills funktionen för glömt lösenord finns.

    python -m app.manage_user du@foretag.se "Ditt namn"

Lösenordet frågas efter och visas inte på skärmen.
"""

import getpass
import sys

from app.core.security import hash_password
from app.database import SessionLocal
from app.models import UserDB


def main() -> int:
    if len(sys.argv) < 2:
        print('Användning: python -m app.manage_user e-post ["Namn"]')
        return 1

    email = sys.argv[1].strip().lower()
    name = sys.argv[2].strip() if len(sys.argv) > 2 else None

    password = getpass.getpass("Lösenord: ")

    if len(password) < 8:
        print("Lösenordet måste vara minst 8 tecken.")
        return 1

    if password != getpass.getpass("Upprepa lösenord: "):
        print("Lösenorden matchar inte.")
        return 1

    db = SessionLocal()

    try:
        user = db.query(UserDB).filter(UserDB.email == email).first()

        if user is not None:
            user.password_hash = hash_password(password)
            db.commit()
            print(f"Lösenordet är bytt för {email}.")
            return 0

        if not name:
            print("Kontot finns inte. Ange även namn för att skapa det.")
            return 1

        db.add(UserDB(name=name, email=email, password_hash=hash_password(password)))
        db.commit()
        print(f"Kontot {email} är skapat.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
