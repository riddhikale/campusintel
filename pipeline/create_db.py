from pipeline.db import engine
from pipeline.models import Base

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    print("Tables created.")