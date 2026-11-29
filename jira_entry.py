#!/usr/bin/env python3
"""Jira Entry: log Jira issues into one local CSV file that Jira's CSV importer accepts.

    python3 jira_entry.py              interactive menu
    python3 jira_entry.py add          add entries
    python3 jira_entry.py list         list saved entries
    python3 jira_entry.py delete N     delete entry number N
    python3 jira_entry.py fields       choose which fields each entry has
    python3 jira_entry.py export       write a Jira import CSV into exports/

Every entry is written to jira_issues.csv (next to this script) as soon as you
save it. The fields you collect live in jira_fields.json; change them with the
`fields` command or by editing that file. Needs only Python 3.8+.
"""

import argparse
import csv
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent

TYPES = {
    "text": "one line of text",
    "multiline": "several lines (e.g. a description)",
    "choice": "pick one value from a list",
    "multi": "several values, comma-separated (e.g. labels)",
    "date": "a date, YYYY-MM-DD",
    "number": "a number",
}

DEFAULT_FIELDS = [
    {"name": "Summary", "type": "text", "required": True},
    {"name": "Issue Type", "type": "choice", "required": True,
     "choices": ["Story", "Task", "Bug", "Epic"], "default": "Task"},
    {"name": "Description", "type": "multiline"},
    {"name": "Priority", "type": "choice",
     "choices": ["Highest", "High", "Medium", "Low", "Lowest"], "default": "Medium"},
    {"name": "Labels", "type": "multi", "hint": "no spaces inside a label"},
]

# Common Jira fields offered by the field picker. Anything else (including your
# Jira's custom fields) can be added as a custom field.
CATALOG = [
    {"name": "Assignee", "type": "text", "hint": "Jira user name or email"},
    {"name": "Reporter", "type": "text", "hint": "Jira user name or email"},
    {"name": "Component", "type": "multi"},
    {"name": "Fix Version", "type": "multi"},
    {"name": "Affects Version", "type": "multi"},
    {"name": "Due Date", "type": "date"},
    {"name": "Story Points", "type": "number"},
    {"name": "Sprint", "type": "text"},
    {"name": "Environment", "type": "multiline"},
    {"name": "Status", "type": "choice", "choices": ["To Do", "In Progress", "Done"]},
]

NUMBER_RE = re.compile(r"^-?\d+(\.\d+)?$")


class Cancelled(Exception):
    """The user closed input (Ctrl+D / Ctrl+Z) while being asked something."""


# --------------------------------------------------------------------------- files

def write_atomic(path, write):
    """Write via a temp file + rename, so a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            write(f)
        os.replace(tmp, str(path))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load_fields(path):
    if not path.exists():
        save_fields(path, DEFAULT_FIELDS)
        return [dict(f) for f in DEFAULT_FIELDS]
    try:
        with open(path, encoding="utf-8-sig") as f:
            fields = json.load(f)
    except ValueError as e:
        sys.exit(f"{path} is not valid JSON: {e}")
    if not isinstance(fields, list):
        sys.exit(f"{path} must contain a list of fields.")
    problems, seen = [], set()
    for i, fd in enumerate(fields, 1):
        if not isinstance(fd, dict):
            problems.append(f"item {i} is not an object")
            continue
        fd["name"] = str(fd.get("name", "")).strip()
        fd.setdefault("type", "text")
        if not fd["name"]:
            problems.append(f"field {i} has no name")
        elif fd["name"] in seen:
            problems.append(f"'{fd['name']}' is listed twice")
        seen.add(fd["name"])
        if fd["type"] not in TYPES:
            problems.append(f"'{fd['name']}' has unknown type '{fd['type']}' "
                            f"(use one of: {', '.join(TYPES)})")
        if fd["type"] == "choice" and not fd.get("choices"):
            problems.append(f"'{fd['name']}' is a choice field but has no \"choices\" list")
    if "Summary" not in seen:
        problems.append("Jira requires a 'Summary' field")
    if problems:
        sys.exit(f"Problem in {path}:\n  - " + "\n  - ".join(problems))
    return fields


def save_fields(path, fields):
    write_atomic(path, lambda f: f.write(json.dumps(fields, indent=2) + "\n"))


def load_entries(path, fields):
    """Read the CSV back into a list of {field name: value} dicts.

    Multi-value fields are stored the way Jira wants them: the same column
    header repeated once per value. They come back as lists.
    """
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if not rows:
        return []
    header = [h.strip() for h in rows[0]]
    multi = {fd["name"] for fd in fields if fd["type"] == "multi"}
    multi |= {h for h in header if header.count(h) > 1}
    entries = []
    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue
        cells = {}
        for name, cell in zip(header, row):
            cells.setdefault(name, []).append(cell)
        entry = {}
        for name, values in cells.items():
            if name in multi:
                entry[name] = [v.strip() for v in values if v.strip()]
            else:
                entry[name] = next((v for v in values if v.strip()), "")
        entries.append(entry)
    return entries


def write_csv(path, entries, columns, fields):
    multi = {fd["name"] for fd in fields if fd["type"] == "multi"}
    multi |= {c for c in columns if any(isinstance(e.get(c), list) for e in entries)}

    def as_list(value):
        if isinstance(value, list):
            return value
        return [value] if value else []

    widths = {c: max([len(as_list(e.get(c))) for e in entries] + [1]) if c in multi else 1
              for c in columns}

    def write(f):
        out = csv.writer(f)
        out.writerow([c for c in columns for _ in range(widths[c])])
        for e in entries:
            row = []
            for c in columns:
                if c in multi:
                    values = as_list(e.get(c))
                    row += values + [""] * (widths[c] - len(values))
                else:
                    row.append(e.get(c) or "")
            out.writerow(row)

    write_atomic(path, write)


def save_entries(path, entries, fields):
    """Rewrite the working CSV. Columns of fields you've removed are kept so no data is lost."""
    columns = [fd["name"] for fd in fields]
    for e in entries:
        columns += [k for k in e if k not in columns]
    while True:
        try:
            write_csv(path, entries, columns, fields)
            return True
        except PermissionError:
            if not confirm(f"Can't write {path.name}. Is it open in another program "
                           f"(Excel, for example)? Close it, then retry?", True):
                return False


# --------------------------------------------------------------------------- input

def ask(prompt):
    try:
        return input(prompt)
    except EOFError:
        print()
        raise Cancelled


def confirm(question, default):
    hint = "[Y/n]" if default else "[y/N]"
    while True:
        answer = ask(f"{question} {hint} ").strip().lower()
        if not answer:
            return default
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False


def ask_number(prompt, low, high):
    while True:
        raw = ask(prompt).strip()
        if not raw:
            return None
        if raw.isdigit() and low <= int(raw) <= high:
            return int(raw)
        print(f"  ! enter a number from {low} to {high} (or press Enter to go back)")


def convert(fd, raw):
    """Check and normalise one answer. Returns (value, error message or None)."""
    kind = fd["type"]
    if kind == "multi":
        if isinstance(raw, list):
            raw = ",".join(raw)
        values = []
        for part in raw.split(","):
            part = part.strip()
            if part and part not in values:
                values.append(part)
        return values, None
    if kind == "multiline":
        return raw, None
    raw = raw.strip()
    if not raw:
        return "", None
    if kind == "choice":
        choices = fd["choices"]
        for choice in choices:  # an exact value wins over a list position ("3" in 1, 2, 3, 5, 8)
            if choice == raw:
                return choice, None
        for choice in choices:
            if choice.lower() == raw.lower():
                return choice, None
        if raw.isdigit() and 1 <= int(raw) <= len(choices):
            return choices[int(raw) - 1], None
        return None, "pick a number from the list, or type one of: " + ", ".join(choices)
    if kind == "date":
        try:
            datetime.strptime(raw, "%Y-%m-%d")
        except ValueError:
            return None, "use the format YYYY-MM-DD, for example 2026-12-31"
        return raw, None
    if kind == "number":
        if not NUMBER_RE.match(raw):
            return None, "enter a number, for example 3 or 0.5"
        return raw, None
    return raw, None


def read_multiline(label):
    print(f"{label}  (blank first line skips it; a line with just . finishes)")
    lines = []
    while True:
        try:
            line = input("  | ")
        except EOFError:
            print()
            break
        if line.strip() == ".":
            break
        if not lines and not line.strip():
            break
        lines.append(line)
    return "\n".join(lines).strip("\n")


def prompt_field(fd):
    name, kind = fd["name"], fd["type"]
    required = fd.get("required", False)
    label = name + (" *" if required else "")
    default = fd.get("default", "")
    if isinstance(default, list):
        default = ", ".join(default)
    notes = [n for n in ({"multi": "comma-separated", "date": "YYYY-MM-DD"}.get(kind),
                         fd.get("hint")) if n]
    prompt = label + (f" ({'; '.join(notes)})" if notes else "")
    prompt += (f" [{default}]" if default else "") + ": "
    while True:
        if kind == "multiline":
            raw = read_multiline(label) or default
        else:
            if kind == "choice":
                print("  " + "   ".join(f"{i}) {c}" for i, c in enumerate(fd["choices"], 1)))
            raw = ask(prompt).strip() or default
        value, error = convert(fd, raw)
        if error:
            print("  ! " + error)
        elif required and not value:
            print(f"  ! {name} is required")
        else:
            return value


# --------------------------------------------------------------------------- display

def fmt(value):
    return ", ".join(value) if isinstance(value, list) else str(value)


def print_entry(entry, fields):
    print()
    for fd in fields:
        value = entry.get(fd["name"])
        if not value:
            continue
        text = fmt(value)
        if "\n" in text:
            print(f"  {fd['name']}:")
            for line in text.split("\n"):
                print(f"      {line}")
        else:
            print(f"  {fd['name']}: {text}")
    print()


def list_entries(entries, fields):
    if not entries:
        print("No entries yet.")
        return
    short = [fd["name"] for fd in fields if fd["type"] != "multiline" and fd["name"] != "Summary"]
    for i, e in enumerate(entries, 1):
        print(f"{i:>3}. {e.get('Summary') or '(no summary)'}")
        details = [f"{n}: {fmt(e[n])}" for n in short if e.get(n)]
        if details:
            print("     " + " | ".join(details))


def describe_field(fd):
    text = fd["name"] + (" *" if fd.get("required") else "") + f"  ({fd['type']})"
    if fd["type"] == "choice":
        text += ": " + ", ".join(fd["choices"])
    if fd.get("default"):
        text += f"  [default {fmt(fd['default'])}]"
    return text


# --------------------------------------------------------------------------- commands

def cmd_add(csv_path, fields):
    while True:
        print("\nNew entry  (* = required, Enter accepts the [default], Ctrl+C discards)")
        try:
            entry = {fd["name"]: prompt_field(fd) for fd in fields}
            print_entry(entry, fields)
            if confirm("Save this entry?", True):
                entries = load_entries(csv_path, fields)  # re-read in case it changed meanwhile
                entries.append(entry)
                if save_entries(csv_path, entries, fields):
                    print(f"Saved as entry #{len(entries)} in {csv_path}")
                else:
                    print("Not saved.")
            else:
                print("Entry discarded.")
            if not confirm("Add another?", False):
                return
        except KeyboardInterrupt:
            print("\nCancelled.")
            return


def cmd_list(csv_path, fields):
    list_entries(load_entries(csv_path, fields), fields)


def cmd_delete(csv_path, fields, number=None):
    entries = load_entries(csv_path, fields)
    if not entries:
        print("No entries to delete.")
        return
    if number is None:
        list_entries(entries, fields)
        number = ask_number("Delete which entry number? (Enter to go back) ", 1, len(entries))
        if number is None:
            return
    if not 1 <= number <= len(entries):
        print(f"There is no entry #{number} (you have {len(entries)}).")
        return
    print_entry(entries[number - 1], fields)
    if confirm(f"Delete entry #{number}?", False):
        del entries[number - 1]
        if save_entries(csv_path, entries, fields):
            print("Deleted.")


def default_export_path(csv_path):
    return csv_path.parent / "exports" / f"jira_import_{datetime.now():%Y-%m-%d_%H%M%S}.csv"


def cmd_export(csv_path, fields, output=None, clear=None):
    entries = load_entries(csv_path, fields)
    if not entries:
        print("Nothing to export yet. Add some entries first.")
        return None
    output = output or default_export_path(csv_path)
    write_csv(output, entries, [fd["name"] for fd in fields], fields)
    print(f"Exported {len(entries)} entr{'y' if len(entries) == 1 else 'ies'} to {output}")
    print("Import it with Jira's CSV importer. Columns are already named after Jira fields.")
    if any(fd["type"] == "date" for fd in fields):
        print("In the importer, set the date format to: yyyy-MM-dd")
    if clear is None:
        clear = confirm(f"Start a fresh batch by emptying {csv_path.name}? "
                        f"(the export keeps a copy)", False)
    if clear:
        save_entries(csv_path, [], fields)
        print(f"{csv_path.name} emptied.")
    return output


def pick_field(fields, prompt):
    n = ask_number(prompt, 1, len(fields))
    return None if n is None else n - 1


def add_custom_field(names):
    name = ask("Field name, exactly as you'll map it in Jira (e.g. Team): ").strip()
    if not name:
        return None
    if name in names:
        print(f"  ! '{name}' is already in the list")
        return None
    kinds = list(TYPES)
    for i, k in enumerate(kinds, 1):
        print(f"  {i}. {k:<10} {TYPES[k]}")
    k = ask_number("Type? [1] ", 1, len(kinds))
    fd = {"name": name, "type": kinds[(k or 1) - 1]}
    if fd["type"] == "choice":
        choices = convert({"type": "multi"}, ask("Allowed values, comma-separated: "))[0]
        if not choices:
            print("  ! a choice field needs at least one value")
            return None
        fd["choices"] = choices
    if confirm("Required?", False):
        fd["required"] = True
    return fd


def cmd_fields(fields_path, csv_path, fields):
    original = [dict(f) for f in fields]
    fields = [dict(f) for f in fields]
    while True:
        print("\nFields asked for each entry, in this order (* = required):")
        for i, fd in enumerate(fields, 1):
            print(f"  {i}. {describe_field(fd)}")
        action = ask("\n[a]dd  [r]emove  [m]ove  [t]oggle required  [c]hoices/default  "
                     "[s]ave  [x] cancel: ").strip().lower()
        names = [fd["name"] for fd in fields]

        if action == "a":
            available = [c for c in CATALOG if c["name"] not in names]
            print("Common Jira fields:")
            for i, c in enumerate(available, 1):
                print(f"  {i}. {c['name']}  ({c['type']})")
            print("  c. Custom field (any name, e.g. one of your Jira's custom fields)")
            pick = ask("Add which? (numbers separated by commas, or c): ").strip().lower()
            if pick == "c":
                fd = add_custom_field(names)
                if fd:
                    fields.append(fd)
                continue
            for part in pick.split(","):
                part = part.strip()
                if part.isdigit() and 1 <= int(part) <= len(available):
                    fields.append(dict(available[int(part) - 1]))
                elif part:
                    print(f"  ! skipped '{part}'")

        elif action == "r":
            i = pick_field(fields, "Remove which field #? ")
            if i is None:
                continue
            if fields[i]["name"] == "Summary":
                print("  ! Summary can't be removed. Jira needs it.")
                continue
            removed = fields.pop(i)
            print(f"Removed {removed['name']}. Data already saved for it stays in "
                  f"{csv_path.name} but is left out of exports.")

        elif action == "m":
            i = pick_field(fields, "Move which field #? ")
            if i is None:
                continue
            j = ask_number(f"New position (1-{len(fields)})? ", 1, len(fields))
            if j is not None:
                fields.insert(j - 1, fields.pop(i))

        elif action == "t":
            i = pick_field(fields, "Toggle required for which field #? ")
            if i is not None:
                fields[i]["required"] = not fields[i].get("required", False)
                if not fields[i]["required"]:
                    del fields[i]["required"]

        elif action == "c":
            i = pick_field(fields, "Edit which field #? ")
            if i is None:
                continue
            fd = fields[i]
            if fd["type"] == "choice":
                print(f"Current values: {', '.join(fd['choices'])}")
                raw = ask("New values, comma-separated (Enter keeps them): ")
                choices = convert({"type": "multi"}, raw)[0]
                if choices:
                    fd["choices"] = choices
                    if fd.get("default") and fd["default"] not in choices:
                        del fd["default"]
            current = fmt(fd["default"]) if fd.get("default") else "none"
            raw = ask(f"Default value (Enter keeps: {current}; - clears it): ").strip()
            if raw == "-":
                fd.pop("default", None)
            elif raw:
                value, error = convert(fd, raw)
                if error:
                    print("  ! " + error)
                else:
                    fd["default"] = value

        elif action == "s":
            save_fields(fields_path, fields)
            entries = load_entries(csv_path, original)
            if entries:
                save_entries(csv_path, entries, fields)  # keep column order in step with the fields
            print(f"Saved to {fields_path}")
            return fields

        elif action == "x":
            print("Changes discarded.")
            return original


def menu(args, fields):
    while True:
        count = len(load_entries(args.file, fields))
        print(f"\n=== Jira Entry: {count} entr{'y' if count == 1 else 'ies'} "
              f"in {args.file.name} ===")
        print("[a] Add   [l] List   [d] Delete   [e] Export CSV   [f] Fields   [q] Quit")
        choice = ask("> ").strip().lower()
        if choice == "a":
            cmd_add(args.file, fields)
        elif choice == "l":
            cmd_list(args.file, fields)
        elif choice == "d":
            cmd_delete(args.file, fields)
        elif choice == "e":
            cmd_export(args.file, fields)
        elif choice == "f":
            fields = cmd_fields(args.fields, args.file, fields)
        elif choice == "q":
            return


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Log Jira issues to one local CSV file, ready for Jira's CSV importer.")
    parser.add_argument("--file", type=Path, default=HERE / "jira_issues.csv",
                        help="the CSV that every entry is saved to (default: %(default)s)")
    parser.add_argument("--fields", type=Path, default=HERE / "jira_fields.json",
                        help="the field list (default: %(default)s)")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("add", help="add entries")
    sub.add_parser("list", help="list saved entries")
    p = sub.add_parser("delete", help="delete an entry")
    p.add_argument("number", type=int, nargs="?", help="entry number from `list`")
    sub.add_parser("fields", help="choose which fields each entry has")
    p = sub.add_parser("export", help="write a Jira import CSV")
    p.add_argument("-o", "--output", type=Path,
                   help="where to write it (default: exports/jira_import_<date>.csv)")
    p.add_argument("--clear", action="store_true",
                   help="empty the working file afterwards to start a fresh batch")
    args = parser.parse_args(argv)

    fields = load_fields(args.fields)
    try:
        if args.command == "add":
            cmd_add(args.file, fields)
        elif args.command == "list":
            cmd_list(args.file, fields)
        elif args.command == "delete":
            cmd_delete(args.file, fields, args.number)
        elif args.command == "fields":
            cmd_fields(args.fields, args.file, fields)
        elif args.command == "export":
            cmd_export(args.file, fields, args.output, clear=args.clear)
        else:
            menu(args, fields)
    except (KeyboardInterrupt, Cancelled):
        print("\nBye.")


if __name__ == "__main__":
    main()
