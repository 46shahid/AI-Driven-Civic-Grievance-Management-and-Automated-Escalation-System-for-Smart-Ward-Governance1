"""Print a one-time password reset link, for when nobody can sign in as an administrator.

Run on the server, in the backend folder:  python reset_password.py someone@example.org
"""
import sys

from app.core.database import SessionLocal, engine
from app.core.migrate import upgrade_database
from app.models.user import User
from app.services.password_service import create_link

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    upgrade_database(engine)
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == sys.argv[1]).first()
        if user is None or not user.is_active:
            sys.exit("No active user has that email address.")
        print(f"Works once, for 30 minutes:\n{create_link(db, user, 30)}")
    finally:
        db.close()
