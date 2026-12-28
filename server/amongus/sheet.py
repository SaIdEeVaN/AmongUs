"""CSV for spreadsheets. A team chooses its own name, and a cell that starts like a formula is run by Excel when the organizer
opens the export. Such a cell gets a leading apostrophe, which shows it as text."""
import csv
import re

PLAIN_NUMBER = re.compile(r"[+-]?\d+(\.\d+)?")  # a phone number with +, or a score below zero


def cell(value):
    if not isinstance(value, str):
        return value
    value = value.replace("\r", " ")  # a bare return would start a new row, past the check below
    if value.lstrip()[:1] in ("=", "+", "-", "@") and not PLAIN_NUMBER.fullmatch(value):
        return "'" + value
    return value


class SheetWriter:
    def __init__(self, out):
        self._writer = csv.writer(out, lineterminator="\n")

    def writerow(self, row):
        self._writer.writerow([cell(value) for value in row])
