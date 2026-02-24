from sqlmodel import SQLModel

from app.db import engine


if __name__ == "__main__":
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    print("Schema reset complete.")
