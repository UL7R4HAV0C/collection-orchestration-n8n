from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response
from pydantic import BaseModel, Field

from auth import COOKIE, SESSION_HOURS, CurrentUser, User, cookie_is_secure, from_dashboard, sign_in, sign_out

router = APIRouter()


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=200)


@router.post("/login", dependencies=[Depends(from_dashboard)])
async def login(body: LoginBody, response: Response) -> User:
    user, token = await sign_in(body.username, body.password)
    response.set_cookie(
        COOKIE, token, max_age=SESSION_HOURS * 3600, httponly=True, samesite="strict", secure=cookie_is_secure()
    )
    return user


@router.post("/logout", dependencies=[Depends(from_dashboard)])
async def logout(response: Response, collections_session: Annotated[str | None, Cookie()] = None):
    if collections_session:
        await sign_out(collections_session)
    response.delete_cookie(COOKIE, httponly=True, samesite="strict", secure=cookie_is_secure())
    return {"success": True}


@router.get("/me")
async def me(user: CurrentUser) -> User:
    return user
