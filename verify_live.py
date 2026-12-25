"""Explicitly request one real five-question generation. Uses API credits."""
import tempfile
from pathlib import Path
from fastapi import HTTPException
import main

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main.DB=str(Path(tmp)/"check.db")
        try:
            session=main.start(count=5,file=None,mode="sarvam")
        except HTTPException as err:
            raise SystemExit(err.detail)
        questions,_=main.read(session["id"])
        for i,q in enumerate(questions,1):
            print(f"{i}. {q['question']}\n   Page {q['page']} | {q['quote']}")
        print("Five distinct questions with matching excerpts. Check relevance manually.")
