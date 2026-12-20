---
name: book-import
description: "Use when importing an EPUB into the user's book library: identifying its title, author, series and volume, filing it in the library, converting it to TXT and HTML with book-convert, and writing its metadata and reading-progress notes. Do not use for developing or modifying the Book Companion application or its scripts."
argument-hint: "[path to EPUB, default _incoming/epubs/]"
---

# Book Import

Paths that start with `../` are relative to this skill's own folder; all other paths are relative to the library root, the folder you run commands from.

Before starting, read `../book-companion/library.md` (layout, file safety). The reading-progress template is in `../book-companion/spoiler-rules.md`.

The user may simply place an EPUB in `_incoming/epubs/` and ask you to import it. They shouldn't have to give its author, title, series or destination when the file establishes them.

## 1. Inspect and identify

1. Find the EPUB without scanning unrelated folders.
2. Identify it from its embedded metadata, with Calibre's `ebook-meta` or the archive's metadata files, and, where that is incomplete or contradictory, from its front matter: title page, copyright page, series information. Never read story content for this.
3. Establish what you can of the fields in `metadata.md` (section 4). Keep the original publication apart from the edition the EPUB represents; don't silently combine them.
4. If the series or volume is still missing or ambiguous, look it up narrowly on the web by exact ISBN, title and author. Prefer the publisher's book or series page and the author's official bibliography, with library catalog records to corroborate; retailer and aggregator records are secondary, and search snippets alone are never enough. Record the source URLs, the dates checked and any conflicts in `metadata.md`. Read only bibliographic facts: no plot summaries, reviews, wiki or character pages, or anything else that could spoil the book.
5. If the series or volume is still uncertain, ask the user, and record their answer as user-confirmed. Don't infer a series from the title or default to volume 1. If they can't confirm, leave the fields unknown, and keep the EPUB in `_incoming/epubs/` until they say how to file it.

## 2. Choose the destination and move the EPUB

1. Check whether the book is already in the library. If it is, compare the files and metadata, and don't overwrite anything or create a duplicate without explaining the situation.
2. A series book goes in `books/<author-slug>/<series-slug>/volumes/<volume>-<book-slug>/`, and a standalone one as `library.md` says.
3. Move the EPUB there unchanged, as `source.epub`, leaving no copy in `_incoming/epubs/`, and verify that it arrived with a plausible size. If a `source.epub` is already there, don't overwrite it: find out whether it's a duplicate or another edition, and ask if needed.

## 3. Convert EPUB to TXT and HTML

Convert it with `book-convert`. It runs Calibre and writes `book.txt`, a plain-text copy, and a `book-html/` folder beside it, from which `book-search` reads the text and the chapter boundaries.

```shell
book-convert '<book-directory>/source.epub' '<book-directory>/book.txt'
```

- Don't convert it any other way, such as running Calibre yourself or writing a converter, unless the user explicitly asks. If `book-convert`, or the Calibre `ebook-convert` it needs, is missing, tell the user exactly what is missing, and ask them to install it or authorize an alternative.
- Neither output should exist yet. If one does, inspect it and resolve the conflict rather than overwriting it; pass `--force`, which replaces both, only when the user explicitly allows it.
- If the conversion fails, or the text comes out garbled or not as UTF-8, report the actual error, and don't mark the import complete. Never edit the converted text by hand.

## 4. Write import notes

Create `metadata.md` with known information and label unknown fields explicitly:

```markdown
# Book metadata

- Title:
- Author(s):
- Series:
- Series number:
- Publisher:
- Edition / publication year:
- Language:
- ISBN:
- Source EPUB: source.epub
- Converted text: book.txt
- Converted HTML: book-html/
- Import status: imported

## Metadata notes

- Record discrepancies, uncertain fields, source URLs and dates checked, and how each field was resolved.
```

Reading progress lives in one `reading-progress.md` per series, in the series directory; a standalone novel has its own in its book directory. Never create one inside a volume's directory. Importing a book says nothing about what the user has read:

- If the series (or standalone book) has no `reading-progress.md` yet, create it from the template in `spoiler-rules.md` with `volume: 1` (omitted for a standalone), `status: not started`, the other numbers empty, and `updated` set to today. If the user says they have already read earlier books, record that instead.
- If it already exists, don't change it. Importing a later volume never advances or resets progress.

Create `series.md` only when it's useful: for neutral series-level bibliographic facts and, once the user has read enough, spoiler-safe world information. Never put plot from unread books in it.

## 5. Verify and report

1. Run `book-search check <series-or-standalone-directory>`. It prints only counts, never titles or text, and also validates `reading-progress.md`. Record any warning in `metadata.md`. If it reports that chapter numbering restarts in each part, add a note to `reading-progress.md`, and tell the user that progress in that volume needs the part (for example "Book Two, chapter 5").
2. Check that `book.txt` begins with plausible book content and has later chapter headings, or other evidence that the conversion didn't truncate it. Look at headings only, not story content.
3. Run `book-library check`, and resolve any error it reports for the new book. It also catches a missing `source.epub`, `book.txt`, `book-html/`, `metadata.md` or `reading-progress.md`.

The import is complete only when these pass and `_incoming/epubs/` holds no copy of the EPUB. If conversion fails, keep `source.epub` in the final directory, set **Import status** to incomplete, report the error, and don't move or delete the EPUB as a cleanup step.

Report the identified title, author, series and volume (including uncertainty), the destination, and whether conversion succeeded.
