# backend/scripts/test_rag_live.py
import sys
sys.path.insert(0, '/app')

from app.db.database import SessionLocal
from app.rag.service import get_case_context

if len(sys.argv) < 3:
    print("Usage: python -m scripts.test_rag_live <case_id> <query>")
    sys.exit(1)

case_id = sys.argv[1]
query = " ".join(sys.argv[2:])

db = SessionLocal()
results = get_case_context(case_id=case_id, query=query, db=db)
if not results:
    print("No results.")
for r in results:
    print(r)
db.close()