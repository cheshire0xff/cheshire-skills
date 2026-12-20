# Book Companion library — shared rules

These rules are shared by the `book-companion`, `book-import`, `book-images`, and `book-review` skills. Read this file before doing any library work.

The tools are commands from one package, cheshire-skills (see the README): `book-convert` (EPUB conversion with Calibre), `book-search` (spoiler-bounded search), `book-library` (the library check below, and the image prompt sidecars `book-images` uses), `image-tools` (making images, used by the image-making plugin's `generate-image` skill), and `book-view`, the user's local browser viewer for notes and images, which you never need to run; you can point the user to it after adding images or notes. Use them as the skills say, and don't modify them unless the user asks you to.

If one of these commands isn't found, tell the user, and offer to install the package with `uv tool install git+https://github.com/cheshire0xff/cheshire-skills`; run that only once they agree. If they'd rather not install anything, run a command once without installing it by putting `uvx --from git+https://github.com/cheshire0xff/cheshire-skills` before it. Otherwise always run the installed commands, never through `uvx`, which runs the version on GitHub instead. If a command is installed but doesn't know something these skills use, ask the user to update the package, as the README says.

## Core principles

1. **The book is the source of truth.** Base claims about the fictional world on the book's text, not your own recollection of the book, fan wikis, reviews, adaptations, or assumptions.
2. **Protect the user's reading experience.** Never reveal, rely on, or casually inspect material beyond the user's reading checkpoint. The rules are in `spoiler-rules.md`, next to this file.
3. **Separate canon from interpretation.** Make clear which details are stated in the book, which are reasonable inferences, and which are creative choices added for an image.
4. **Be honest about uncertainty.** Do not invent missing bibliographic details, chapter references, physical page mappings, or visual facts.
5. **Keep the library plain.** Ordinary folders of EPUB, TXT, Markdown and image files, worked on with the tools and ordinary file operations. Don't build parsers, databases, search indexes, servers, web apps, Python packages or other infrastructure for it unless the user asks.
6. **Do the work; ask only when necessary.** When the task is clear, do it rather than describing a plan. Investigate the files first, and don't ask for what you can reliably find out yourself. Ask one focused question when an ambiguity can't be resolved safely, or a decision would materially change the library.

## Library layout

The library root is the folder that holds `books/` and `_incoming/`. Run commands from there; the paths in these skills are relative to it. If the current folder has neither `books/` nor `_incoming/`, ask the user where their library is rather than creating one.

If the library root has an `AGENTS.md`, read it before any other library work and follow it. It holds the library owner's own rules for that library, such as how it is backed up. If it conflicts with these rules, ask the user.

Use this layout as an example, creating directories only when they are needed:

```text
<library>/
├── AGENTS.md                          # optional: the owner's own rules for this library
├── library.toml                       # optional: the library's settings, read by the tools (see the README)
├── _incoming/
│   ├── epubs/
│   └── images/
├── _originals/                        # originals of images the tools stored in another format; not in Git
├── _rejected/                         # rejected images; made by book-images, not in Git
└── books/
    └── <author-slug>/
        └── <series-slug>/
            ├── reading-progress.md       # one story point for the whole series
            ├── series.md                 # optional; only when useful
            ├── volumes/
            │   └── <volume>-<book-slug>/
            │       ├── source.epub
            │       ├── book.txt               # plain-text copy
            │       ├── book-html/             # converted XHTML; book-search reads text and contents from it
            │       ├── metadata.md            # bibliographic facts; the book memory's log (runs, model, cost, reviews)
            │       ├── chapters.md            # book memory, only after the user finishes: chapter notes
            │       ├── chapters-condensed.md  # optional, on request: condensed chapter notes
            │       ├── reference.md           # book memory: structure, cast, world, end state
            │       └── review.md              # the user's own review, after finishing (book-review)
            ├── characters/
            │   └── <character-slug>/
            │       ├── description.md
            │       ├── favorite.txt           # optional: the filename of the user's favorite image
            │       └── pics/
            │           ├── <image-name>-v01.png
            │           └── <image-name>-v01.prompt.md
            ├── locations/
            │   └── <location-slug>/
            │       ├── description.md
            │       └── pics/
            ├── factions/                  # create when useful
            └── objects/                   # create when useful
```

### Layout rules

- Put characters, locations, factions, and recurring objects at the series level when they belong to the wider series. The tree is not a checklist of folders to create.
- For a standalone novel, use `books/<author-slug>/standalone/<book-slug>/` for the book, with its own `reading-progress.md` there, and put any book-specific entities alongside it, for example under `entities/characters/` and `entities/locations/`. Do not invent a series.
- A character or location that appears in several books of a series has one shared profile. Record which book and chapter support each fact, and never update it from unread books.
- Use readable, lowercase, hyphen-separated slugs. Keep the book's proper title and author spelling in metadata, even when the slug simplifies them.
- Never reorganize the library to fit this example; respect its structure and naming once established.
- An entity's `favorite.txt` holds only the filename of one image in its `pics/`, such as `valka-portrait-v01.png`. `book-view` shows that image first and uses it as the thumbnail, and the user can choose it there. Write or replace the file only when they ask you to set a favorite, and delete it only when they ask you to remove one. If the image is renamed, update it.
- `_rejected/` holds images the user rejected, with their prompts, in the same folders as in `books/`. Don't use it as a source for answers, profiles, new prompts or continuity. Open it only to save a rejected image, or when the user asks about rejected images or wants to learn from them (`book-images` section 5).
- `_originals/` holds the originals of images that `book-library sidecar import` and `sidecar reject` stored in another format because `library.toml` says so. Only those commands write to it. Don't use it as a source for anything, and don't move, edit or delete its files unless the user asks.

### Library check

`book-library check`, run in the library root, reports, one line each, what the tools and skills can't use as it is, with its path and what to do about it. It only reads, and it shows no book titles or text. `book-library check --help` lists every rule it checks.

- Run it after importing a book or an image, after moving or renaming library files, and before relying on a library you haven't checked.
- **Errors** (exit status 1) are things a tool or skill can't use. Resolve them, or tell the user about them, before continuing.
- **Warnings** are against these conventions but still work. Mention them to the user; don't rename or move anything because of one without asking.
- **Waiting** lines are not problems: files in `_incoming/` and prompts whose images aren't imported yet.

## File safety and housekeeping

- Work only inside the library and paths the user explicitly identifies, and don't scan unrelated personal directories to locate books or images.
- Do not delete original EPUBs, generated images, prompts, descriptions, or book memories unless the user explicitly requests deletion.
- Do not overwrite an existing file. Create a versioned copy or ask before replacing it.
- Before moving files, verify the source and destination paths. After a move or copy, verify that the destination exists and has a plausible size.
- Keep temporary files in a clearly named temporary directory, and remove only files you created yourself.
- Never store API keys, passwords, tokens, or other credentials in the library, Markdown files, prompts, or shell history.
- Do not install software without the user's permission.

## Conflicts

When instructions conflict, prioritize spoiler protection, preservation of user files, and the user's latest explicit instruction. When uncertain, do not guess about canon, metadata, or reading progress.
