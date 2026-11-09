import getpass

from pipeline.auth import ROLES, create_user
from pipeline.db import SessionLocal, engine
from pipeline.models import Base


def main():
    Base.metadata.create_all(engine)          
    username = input("Username: ")
    role = input(f"Role {ROLES}: ").strip().lower()
    password = getpass.getpass("Password (min 10 chars, letters and digits): ")
    if password != getpass.getpass("Repeat password: "):
        print("Passwords do not match.")
        return

    with SessionLocal() as session:
        try:
            user = create_user(session, username, password, role, actor="cli")
            print(f"Created user '{user.username}' with role '{user.role}'")
        except ValueError as err:
            print(f"Could not create user: {err}")


if __name__ == "__main__":
    main()