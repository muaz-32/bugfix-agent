"""Import contacts from CSV text."""
import csv
from dataclasses import dataclass


@dataclass
class Contact:
    name: str
    email: str
    company: str = ""


def parse_line(line: str) -> list[str]:
    return [field.strip() for field in next(csv.reader([line], skipinitialspace=True))]


def import_contacts(text: str) -> list[Contact]:
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return []
    header = parse_line(lines[0])
    contacts = []
    for line in lines[1:]:
        row = dict(zip(header, parse_line(line)))
        contacts.append(Contact(row["name"], row["email"], row.get("company", "")))
    return contacts
