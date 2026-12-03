from ai import reindex
from db import SessionLocal

if __name__ == "__main__":
    with SessionLocal() as db:
        print("Embeddings updated:", reindex(db))
