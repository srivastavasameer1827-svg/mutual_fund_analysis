"""Day 2 entry point: clean the raw CSVs, then build and verify the database.

Usage:  python run.py
"""

from data_cleaning import main as clean_all
from build_database import main as build_db


def main() -> None:
    clean_all()
    build_db()


if __name__ == "__main__":
    main()
