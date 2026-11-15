from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, get_current_workspace
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.auth import AuthResponse, LoginRequest, SignupRequest
from app.schemas.user import UserOut
from app.schemas.workspace import WorkspaceOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    # 60 minutes for access token
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        domain=settings.COOKIE_DOMAIN,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/"
    )
    # 7 days for refresh token
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        domain=settings.COOKIE_DOMAIN,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path="/"
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(
        key="access_token",
        domain=settings.COOKIE_DOMAIN,
        path="/"
    )
    response.delete_cookie(
        key="refresh_token",
        domain=settings.COOKIE_DOMAIN,
        path="/"
    )


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(data: SignupRequest, response: Response, db: Annotated[Session, Depends(get_db)]):
    user, workspace, access_token, refresh_token = AuthService.signup(db, data)
    set_auth_cookies(response, access_token, refresh_token)
    return {
        "user": {
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "role": getattr(user.role, "value", user.role),
            "workspace_id": str(user.workspace_id),
            "active": user.active,
            "created_at": user.created_at.isoformat()
        },
        "workspace": {
            "id": str(workspace.id),
            "name": workspace.name,
            "plan": workspace.plan,
            "settings": workspace.settings or {},
            "created_at": workspace.created_at.isoformat()
        },
        "message": "Account created successfully"
    }


@router.post("/login")
def login(data: LoginRequest, response: Response, db: Annotated[Session, Depends(get_db)]):
    try:
        user, workspace, access_token, refresh_token = AuthService.login(db, data)
        set_auth_cookies(response, access_token, refresh_token)
        return {
            "user": {
                "id": str(user.id),
                "name": user.name,
                "email": user.email,
                "role": getattr(user.role, "value", user.role),
                "workspace_id": str(user.workspace_id),
                "active": user.active,
                "created_at": user.created_at.isoformat()
            },
            "workspace": {
                "id": str(workspace.id),
                "name": workspace.name,
                "plan": workspace.plan,
                "settings": workspace.settings or {},
                "created_at": workspace.created_at.isoformat()
            },
            "message": "Login successful"
        }
    except Exception as e:
        import traceback
        print(f"ERROR: {str(e)}")
        print(traceback.format_exc())
        raise


@router.post("/refresh", status_code=status.HTTP_200_OK)
def refresh_session(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    refresh_token: Annotated[str | None, Cookie()] = None,
):
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token cookie"
        )
    user, new_access_token, new_refresh_token = AuthService.refresh_tokens(db, refresh_token)
    set_auth_cookies(response, new_access_token, new_refresh_token)
    return {"message": "Token refreshed successfully"}


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(response: Response):
    clear_auth_cookies(response)
    return {"message": "Logged out successfully"}


@router.get("/me")
def get_current_user_profile(
    current_user: Annotated[User, Depends(get_current_user)],
    current_workspace: Annotated[Workspace, Depends(get_current_workspace)]
):
    return {
        "user": {
            "id": str(current_user.id),
            "name": current_user.name,
            "email": current_user.email,
            "role": getattr(current_user.role, "value", current_user.role),
            "workspace_id": str(current_user.workspace_id),
            "active": current_user.active,
            "created_at": current_user.created_at.isoformat()
        },
        "workspace": {
            "id": str(current_workspace.id),
            "name": current_workspace.name,
            "plan": current_workspace.plan,
            "settings": current_workspace.settings or {},
            "created_at": current_workspace.created_at.isoformat()
        },
        "message": "User profile retrieved"
    }
