# Jira Entry

A small tool for logging Jira issues on your own computer. Each entry you save goes straight into
**one file**, `jira_issues.csv`, which is already in the format Jira's CSV importer expects. When
you're ready, export a copy and import it into Jira.

There are two ways to use it. Both share the same files:

- **`jira_entry.html`**: a page you open in your browser. Nothing to install, and it works offline.
- **`jira_entry.py`**: the same features in a terminal (Python 3.8+).

## The browser page

Double-click `jira_entry.html` to open it in your browser.

**In Chrome or Edge**, the page writes directly to a file on your computer:

1. The first time, choose **Choose folder** and pick a folder for your entries. Give it a folder
   of its own (e.g. `Documents/Jira entries`), because browsers won't let a page use Documents or
   Downloads itself. To share files with `jira_entry.py`, pick this repo's folder.
2. Allow the page to edit files there. It creates `jira_issues.csv` and `jira_fields.json`.
3. Next time, the page remembers the folder. At most you'll click **Reconnect** once.

**In Firefox or Safari**, browsers don't let pages write to your files. The page keeps entries in
the browser instead, and **Export CSV** downloads the file.

Using the page:

- **Fill in the form and save.** Each entry is written to `jira_issues.csv` right away.
  `Enter` moves to the next field, and `Ctrl`+`Enter` (or `⌘`+`Enter`) saves. Labels and other
  multi-value fields take one value at a time: press Enter or type a comma after each.
- **Edit or delete** entries from the list. Deleting gives you a few seconds to **Undo**.
- **Fields** lets you choose which fields each entry has (see below).
- **Export CSV** writes `exports/jira_import_<date-time>.csv` into your folder and shows the Jira
  import steps. Tick the box to empty `jira_issues.csv` so your next batch starts fresh.
- A half-typed entry survives closing the tab.

## The terminal version

```bash
python3 jira_entry.py
```

(On Windows, use `py jira_entry.py`.) This opens a menu: Add, List, Delete, Export CSV, Fields,
Quit. Each action is also a direct command: `add`, `list`, `delete 3`, `fields`, and
`export [-o file.csv] [--clear]`. Run `python3 jira_entry.py -h` for details.

## Choose your fields

The default fields are **Summary, Issue Type, Description, Priority and Labels**. To change
them, use **Fields** on the page (or `[f] Fields` in the terminal menu). From there you can:

- add common Jira fields: Assignee, Reporter, Component, Fix Version, Affects Version,
  Due Date, Story Points, Sprint, Environment, Status
- add **custom fields** with any name, such as one of your Jira's custom fields
- remove fields, reorder them, mark them required, or set the allowed values and defaults
  (for example your project's issue types)

Your choices are saved in `jira_fields.json`. You can also edit that file directly:

```json
{"name": "Team", "type": "choice", "choices": ["Web", "Mobile"], "required": true, "default": "Web"}
```

| type        | on the page               | in the terminal                                  |
|-------------|---------------------------|--------------------------------------------------|
| `text`      | one-line box              | one line                                         |
| `multiline` | text area                 | several lines; finish with a line of just `.`    |
| `choice`    | buttons (or a drop-down)  | a number from the list, or the value itself      |
| `multi`     | values added one by one   | comma-separated values                           |
| `date`      | date picker               | `YYYY-MM-DD`                                     |
| `number`    | one-line box              | e.g. `3` or `0.5`                                |

Multi-value fields are exported as repeated columns (e.g. `Labels,Labels`), as Jira needs.

Jira requires `Summary`, so it can't be removed. If you remove another field, data you already
saved for it stays in `jira_issues.csv` but is left out of exports.

## Import into Jira

1. Choose **Export CSV** on the page, or run `python3 jira_entry.py export`.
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
| `jira_entry.html`        | the browser page                                                 |
| `jira_entry.py`          | the terminal version                                             |
| `jira_fields.json`       | your field list                                                  |
| `jira_issues.csv`        | your entries, updated each time you save one (not committed)     |
| `exports/`               | the CSV files you've exported (not committed)                    |

On the page, **Change** picks a different folder (one per project works well). In the
terminal, use `--file` and `--fields`:

```bash
python3 jira_entry.py --file ~/jira/proj.csv --fields ~/jira/proj_fields.json
```

## Tests

```bash
python3 -m unittest -v
```
