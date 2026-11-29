# Jira Entry

A small command-line tool for logging Jira issues on your own computer. Each entry you save
goes straight into **one file**, `jira_issues.csv`, which is already in the format Jira's CSV
importer expects. When you're ready, export a copy and import it into Jira.

You only need Python 3.8 or newer. There is nothing to install.

## Run it

```bash
python3 jira_entry.py
```

(On Windows, use `py jira_entry.py`.)

This opens a menu:

```
=== Jira Entry: 2 entries in jira_issues.csv ===
[a] Add   [l] List   [d] Delete   [e] Export CSV   [f] Fields   [q] Quit
```

- **Add** asks for each field in turn. Required fields are marked `*`, and pressing Enter accepts
  the `[default]`. You see a preview before saving, and the entry is written to
  `jira_issues.csv` immediately.
- **List** and **Delete** show your saved entries or remove one.
- **Export CSV** writes `exports/jira_import_<date-time>.csv`. It can then empty
  `jira_issues.csv` so your next batch starts fresh. The export keeps a copy of everything.

Each action is also a direct command: `add`, `list`, `delete 3`, `fields`, and
`export [-o file.csv] [--clear]`. Run `python3 jira_entry.py -h` for details.

## Choose your fields

The default fields are **Summary, Issue Type, Description, Priority and Labels**. To change
them, choose `[f] Fields` in the menu (or run `python3 jira_entry.py fields`). From there you can:

- add common Jira fields: Assignee, Reporter, Component, Fix Version, Affects Version,
  Due Date, Story Points, Sprint, Environment, Status
- add **custom fields** with any name, such as one of your Jira's custom fields
- remove fields, reorder them, mark them required, or set the allowed values and defaults
  (for example your project's issue types)

Your choices are saved in `jira_fields.json`. You can also edit that file directly:

```json
{"name": "Team", "type": "choice", "choices": ["Web", "Mobile"], "required": true, "default": "Web"}
```

| type        | what you type                                                        |
|-------------|----------------------------------------------------------------------|
| `text`      | one line                                                             |
| `multiline` | several lines; finish with a line containing just `.`                |
| `choice`    | a number from the list, or the value itself                          |
| `multi`     | comma-separated values (exported as repeated columns, as Jira needs) |
| `date`      | `YYYY-MM-DD`                                                         |
| `number`    | e.g. `3` or `0.5`                                                    |

Jira requires `Summary`, so it can't be removed. If you remove another field, data you already
saved for it stays in `jira_issues.csv` but is left out of exports.

## Import into Jira

1. Export from the menu, or run `python3 jira_entry.py export`.
2. In Jira, open the CSV importer (see Atlassian's guide,
   [Create work items using the CSV importer](https://support.atlassian.com/jira-software-cloud/docs/create-issues-using-the-csv-importer/)),
   and pick the exported file.
3. Map each column to its Jira field. The columns are named after the Jira fields, and repeated
   columns such as `Labels` all map to the same field.
4. If you collect dates, set the importer's date format to `yyyy-MM-dd`.

Choice values such as Issue Type, Priority and Status must match values that exist in your
Jira project. Set them under **Fields → choices**.

## Files

| file                     | what it is                                                       |
|--------------------------|------------------------------------------------------------------|
| `jira_entry.py`          | the tool                                                         |
| `jira_fields.json`       | your field list                                                  |
| `jira_issues.csv`        | your entries, updated each time you save one (not committed)     |
| `exports/`               | the CSV files you've exported (not committed)                    |

Use `--file` and `--fields` to keep these files somewhere else, for example one pair per project:

```bash
python3 jira_entry.py --file ~/jira/proj.csv --fields ~/jira/proj_fields.json
```

## Tests

```bash
python3 -m unittest -v
```
