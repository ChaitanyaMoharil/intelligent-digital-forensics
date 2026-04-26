import warnings
warnings.filterwarnings("ignore")
from passlib.context import CryptContext
from sqlalchemy import create_engine, text

ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
new_hash = ctx.hash("admin123")

engine = create_engine("postgresql://idf_user:idf_pass_2025@postgres:5432/idf_db")

with engine.connect() as conn:
    conn.execute(
        text("UPDATE investigators SET hashed_password = :h WHERE username = 'admin'"),
        {"h": new_hash}
    )
    conn.commit()

print("Password updated successfully")
print("Hash:", new_hash)