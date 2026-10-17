from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from pipeline.models import Branch, BranchAlias

CONFIG_PATH = Path("config/branch_aliases.yaml")


def seed_branches(session: Session, path: Path = CONFIG_PATH) -> None:
    mapping = yaml.safe_load(path.read_text(encoding="utf-8"))

    for standard_name, aliases in mapping.items():
        branch = session.scalar(select(Branch).where(Branch.standard_name == standard_name))
        if branch is None:
            branch = Branch(standard_name=standard_name)
            session.add(branch)
            session.flush()                      # gives branch.id

        for alias in aliases:
            alias = alias.strip().lower()
            exists = session.scalar(select(BranchAlias).where(BranchAlias.alias == alias))
            if exists is None:
                session.add(BranchAlias(alias=alias, branch_id=branch.id))

    session.commit()


if __name__ == "__main__":
    from pipeline.db import SessionLocal

    with SessionLocal() as session:
        seed_branches(session)
    print("Branches and aliases seeded.")