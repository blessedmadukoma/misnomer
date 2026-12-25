# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `Suggestions`: pairs each unused code (`Notes`) with an unexpected value (`Flags`) that matches it ignoring case, or by close spelling (`difflib.get_close_matches`, `n=2`, cutoff 0.75), and prints the value's row count.

### Changed

- The example data now has a case mismatch (`r` for `R`) and a misspelt code (`PENDNIG` for `PENDING`).
- A cell that holds several comma-separated codes is now split before the comparison, unless the whole cell is a listed code. A code repeated in one cell counts once for that row.

## [0.1.2] - 2026-12-12

### Added

- Code readers for bullet lines (`•` and `·`), unbulleted `code: meaning` lines (two or more), and standalone slash-separated lists (such as `Open/ Closed/ Planning`), deduplicated across readers.
- Blank value reporting (`Nulls` and `Blanks`) across every described column, counting SQL `NULL` and empty or whitespace-only text (including non-breaking spaces `\xa0`) without treating sentinel text like `None` or `N/A` as blanks.
- Dedicated `misnomer.extract` module and typed `ColumnReport` / `ColumnError` results separating SQL checks from CLI output formatting.

### Changed

- Coded columns now report empty and whitespace-only strings under `Blanks` instead of `Flags`, and always print `Nulls` and `Blanks` lines.
- Columns without extracted codes run a single-pass null/blank count query and print `Nulls` and `Blanks` only when at least one is non-zero.
- Reuses a single SQLite connection across all description CSVs in a run.
- Opens the database read-only, so a check cannot change the data.

### Fixed

- Disabled SQLite double-quoted string literals (`SQLITE_DBCONFIG_DQS_DML`) so nonexistent column names fail loudly instead of evaluating as string literals.
- Stripped leading and trailing whitespace from column names read from description CSVs and safely quoted table and column identifiers.
- Summed counts when mixed SQLite types stringify to the same code instead of overwriting earlier counts.

## [0.1.1] - 2026-12-10

### Added

- One-page site for misnomer.mblessed.space, with a walk-through of a check.
- Walk-through GIF in the README.

### Fixed

- `cp1252` fallback for non-UTF-8 description CSV files.
- Skips description rows with fewer than five fields.

## [0.1.0] - 2026-12-08

### Added

- Initial CLI for checking BIRD-format description CSVs against a SQLite database.
- Quoted-line code reader reporting `Flags`, `Notes`, `Nulls`, and the SQL query for each checked column.
