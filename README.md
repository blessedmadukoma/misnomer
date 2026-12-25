# Misnomer: Definition Check Tool

## What it does

A tool you point at a database and the definitions that explain it. For each definition, it prints what the definition says, what the data shows, and the SQL query it ran to get that evidence, so anyone can paste the query into their own database and get the same result.

![A Misnomer check in six steps: four work in version 0.1.0 and two are planned](docs/walkthrough.gif)

To pause it or go through it step by step, open [misnomer.mblessed.space](https://misnomer.mblessed.space).

## What counts as a definition

A definition is anything that tells a person or an AI agent what the data means. Descriptions of columns and codes are only the first kind. A semantic layer also holds:

- **Metrics**, such as "revenue is the sum of amount, without refunds". The check: do the formula and its filters match the text?
- **Joins**, such as which key links orders to customers. The check: does the join drop or duplicate rows?
- **Business rules**, such as "an active customer ordered in the last 90 days". The check: does the stored logic use the same rule?
- **Saved queries and synonyms** that an agent reuses. The check: do they still return what their names say?

Version 0 reads descriptions only. The roadmap adds the other kinds.

## What you give it

- A SQLite database.
- The files that describe it, in BIRD's description CSV format.

## What v0.1.2 checks

Misnomer reads codes from four kinds of lines in a column's value description:

- Lines that start with a quote.
- Bullet lines (`•` or `·`).
- `code: meaning` lines, when there are two or more.
- Slash lists, such as `Open/ Closed/ Planning`.

It queries every described column. Columns with codes report unexpected values (`Flags`), unused codes (`Notes`), `Nulls`, and `Blanks`. A column without codes prints only `Nulls` and `Blanks` when it has any. `Blanks` counts empty or whitespace-only text; text values such as `None` or `N/A` do not count as blanks.

Not yet released: when an unused code and an unexpected value look like the same code, Misnomer prints the pair under `Suggestions`, with the value's row count. It first compares them ignoring case (`r` and `R`), then by close spelling with Python's `difflib` (cutoff 0.75). A person decides whether to apply the fix.

## How to run it

```bash
uv run misnomer --db examples/shop.sqlite --descriptions examples/descriptions/
```

## Expected output

```text
====== Table: orders ======
------ Column: status ---
Query: SELECT "status", COUNT(*) FROM "orders" GROUP BY "status"
Flags: [('PENDING', 2), ('R', 1)]
Notes: ['r', 'PENDNIG']
Nulls: 0
Blanks: 0
Suggestions:
  - r → R (1 rows)
  - PENDNIG → PENDING (2 rows)
```

## Roadmap

Version 0 does not yet:

- Read dbt YAML files or codebooks.
- Run on its own when the data or the descriptions change (for example in CI), instead of only when someone types the command.
- Check metrics, joins, business rules and saved queries, starting with a dbt project that has metrics.
- Connect to PostgreSQL or other databases.
- Check rules across rows, such as whether a credit raises the account balance.
- Offer a web page where people try it without installing anything: they upload a SQLite database and its description files, and the check runs in their browser, so the data never leaves their computer.
- Grow into an open-source AI agent you point at a database. It detects definitions that the data contradicts. It corrects the ones the data proves, such as a date format, and sends the ones it cannot prove, such as what R means, to a person, with the query as evidence.
- Work with AI agents (for example as an MCP tool), so an agent can check a definition before it relies on it, and so Misnomer can be measured on benchmarks such as BIRD: the same agent with the original descriptions, with Misnomer's flags, and with the fixed descriptions.
