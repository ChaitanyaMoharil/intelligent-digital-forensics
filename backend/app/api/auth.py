from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
import uuid

from app.db.database import get_db
from app.core.security import verify_password, create_access_token, get_password_hash, decode_token
from app.models.investigator import Investigator

router = APIRouter(prefix="/auth", tags=["Authentication"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# ── Schemas ──
class Token(BaseModel):
    access_token: str
    token_type: str
    investigator_id: str
    username: str
    full_name: Optional[str]

class InvestigatorCreate(BaseModel):
    username: str
    email: str
    password: str
    full_name: Optional[str] = None

class InvestigatorOut(BaseModel):
    id: str
    username: str
    email: str
    full_name: Optional[str]
    is_active: bool

# ── Helpers ──
def get_investigator_by_username(db: Session, username: str):
    return db.query(Investigator).filter(Investigator.username == username).first()

def get_current_investigator(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_token(token)
    if payload is None:
        raise credentials_exception
    username: str = payload.get("sub")
    if username is None:
        raise credentials_exception
    investigator = get_investigator_by_username(db, username)
    if investigator is None:
        raise credentials_exception
    return investigator

# ── Routes ──
@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    investigator = get_investigator_by_username(db, form_data.username)
    if not investigator or not verify_password(form_data.password, investigator.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not investigator.is_active:
        raise HTTPException(status_code=400, detail="Inactive investigator account")

    token = create_access_token(data={"sub": investigator.username})
    return Token(
        access_token=token,
        token_type="bearer",
        investigator_id=str(investigator.id),
        username=investigator.username,
        full_name=investigator.full_name
    )

@router.post("/register", response_model=InvestigatorOut)
def register(payload: InvestigatorCreate, db: Session = Depends(get_db)):
    if get_investigator_by_username(db, payload.username):
        raise HTTPException(status_code=400, detail="Username already exists")
    investigator = Investigator(
        username=payload.username,
        email=payload.email,
        hashed_password=get_password_hash(payload.password),
        full_name=payload.full_name
    )
    db.add(investigator)
    db.commit()
    db.refresh(investigator)
    return InvestigatorOut(
        id=str(investigator.id),
        username=investigator.username,
        email=investigator.email,
        full_name=investigator.full_name,
        is_active=investigator.is_active
    )

@router.get("/me", response_model=InvestigatorOut)
def get_me(current_investigator: Investigator = Depends(get_current_investigator)):
    return InvestigatorOut(
        id=str(current_investigator.id),
        username=current_investigator.username,
        email=current_investigator.email,
        full_name=current_investigator.full_name,
        is_active=current_investigator.is_active
    )