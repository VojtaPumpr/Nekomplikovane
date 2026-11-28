"""FastAPI dependencies: current user and role checks (always enforced on the backend)."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .security import decode_token

bearer = HTTPBearer(auto_error=False)


def container(request: Request):
    return request.app.state.container


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), c=Depends(container)
) -> dict:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Chybí přihlášení.")
    try:
        payload = decode_token(creds.credentials, c.settings.jwt_secret)
    except Exception:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Neplatné nebo prošlé přihlášení.")
    user = c.app.get_user(payload["sub"])
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Uživatel neexistuje.")
    return user


def require_roles(*roles: str):
    def dep(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "K této akci nemáte oprávnění.")
        return user

    return dep


def ensure_patient_access(user: dict, patient_id: str | None) -> None:
    """Patients see only themselves; management sees no patient; clinical roles see everyone."""
    if user["role"] == "management":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Vedení má přístup jen k agregovaným statistikám.")
    if patient_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nenalezeno.")
    if user["role"] == "patient" and user.get("patient_id") != patient_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "K tomuto pacientovi nemáte přístup.")
