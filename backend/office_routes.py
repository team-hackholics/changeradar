"""Srushti's calls: answer a question, approve changes, see tasks, mark as done.

The list of calls is in DATA_FORMAT.md. Add them to `router`; main.py already loads it.
Use `store.load(id)` and `store.save(revision)` to read and save.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api")
