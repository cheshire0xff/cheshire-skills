---
name: book-images
description: "Use when preparing a spoiler-safe image-generation prompt for a character, location, faction, object or scene in the user's book library; when making (generating, drawing) that image, or opening the page where the user brings back one they made; when making a character sheet (a model or expression sheet that later images use as a reference), or several candidate sheets to choose a character's design; when importing an image from _incoming/images/ into the library; when choosing which of several images stay or which is the favorite; when rejecting an image or learning from rejected ones; or when recording which model made an image and what it cost. Do not use for developing or modifying the Book Companion application or its scripts."
argument-hint: "<entity and image type, 'generate' to have the agent make it, a number to generate that many different images (as in '5 Valka', or '3 Valka sheets' to choose a character's design), or 'import'; add 'modern' for fan art in present-day clothes, or 'skimpy' for a revealing outfit (adult women only)>"
---

# Book Images

Paths that start with `../` are relative to this skill's own folder; all other paths are relative to the library root, the folder you run commands from.

Before starting, read both shared rule files: `../book-companion/library.md` (layout, file safety) and `../book-companion/spoiler-rules.md` (reading checkpoint, searching the book). Every prompt must follow the spoiler rules.

## How images are made

Every image starts with a prompt saved in a sidecar (sections 1 and 2), is made (section 3) and is imported from `_incoming/images/` (section 4). It is made in one of two ways:

- **By the user, through the manual page.** The page shows them the prompt and reference pictures to copy into any image generator, and saves the image they bring back. Don't give them the prompt to paste instead, and don't ask them to download images into `_incoming/images/` themselves.
- **By you, with a tool you can run**, only when the user asks you to generate, draw or make the image, or asks for a number of images.

If they ask only for the prompt, save the sidecar and offer to open the page. If it isn't clear who should make the image, prepare the prompt and ask. If you can't run the page, such as when you can't run commands, say so; the sidecar stays ready. Never automate an image generator's website or a browser, such as to fetch an image, and never say you made or saved an image when you only wrote a prompt.

## 1. Preparing a prompt

1. Read the reading checkpoint, as `spoiler-rules.md` says. It bounds the research, and the sidecar records it.
2. Search the book only with `book-search`, as `spoiler-rules.md` says. For an image of an earlier moment, search only up to it (`--to "volume 1 chapter 46"`).
3. Read the entity's `description.md` and look at its existing pictures and their sidecars. Keep its look consistent with them, but not the composition (see "Variety"). Compare each sidecar's recorded reading progress with this image's story point: one prepared earlier may lack details established since, and one prepared later, or with no recorded progress, may show details from after this image's moment, which you must not carry over.
4. Keep apart what the book states, what you reasonably infer from it, and what you choose where it says nothing. Choose only what a coherent image needs.
5. Follow the user's direction for this image, such as its style, framing or camera.
6. Add no spoilers through clothes, injuries, relationships, places, props, transformations or states from after the checkpoint.
7. Write a self-contained prompt in plain language, without syntax that only some image generators understand, unless the user asks for it. The image model doesn't know the book or its names: describe what should be visible. Avoid contradictory requirements, and prioritize the details that matter most to the composition.
8. Use reference pictures, such as to keep a character's face or redraw a picture in another style, only if the user chose them or agrees; a kept character sheet counts as agreed (see "Character sheets"). They are sent with the prompt, so none may show anything from after the checkpoint or this image's moment. Say in the prompt what each one is for, in the order they are attached, and list them in that order under **Reference pictures** in the sidecar: the stored image itself, AVIF included, never a converted copy or its original in `_originals/`. Codex takes up to 5, and agy up to 3.

### Entity profile

The research for a prompt is most of an entity profile, so keep it. For a character, location, faction or object:

- If it has no `description.md`, create one from the source-backed details and inferences you collected, in the format of section 2 of `../book-companion/SKILL.md`. No extra research is needed; the profile can grow later.
- If it has one, add the source-backed details it lacks, with their chapter references, without removing or rewriting what is there.
- Never put creative choices in a profile, facial ones included, and never describe the entity from an image. Keep inferences under **Reasonable inferences**.

### Variety

Keep each entity's look consistent, and vary the rest. List these choices under **Creative choices**, unless the book or the user decided them.

- **Composition.** Vary the pose, framing, light and colors, so a new image doesn't repeat earlier ones, but never the style the user wants. Keep what the user wants kept, such as when they ask for a new version with only the background changed, and fit the story moment shown.
- **Faces.** When the book leaves a character's face open, vary the facial choices between characters (face shape, jaw, nose, brow, eye shape, lips, skin texture, signs of age), so they don't all get one generic face.
- **What to compare.** Read the **Prompt** sections of the entity's own sidecars and, for a character, the **Prompt** and **Creative choices** sections of the other characters' sidecars in the series; the rest of each sidecar isn't needed. Use them only to see what not to repeat, never for story details.
- **Canon.** Never change canon details, such as hair, eye or clothing colors, for variety. Vary colors through the light and surroundings, and in details the book leaves open.
- **Style.** There is no series-wide art style, and unrelated places shouldn't look alike for consistency's sake: use the style the user asks for, and let each image follow its own setting. Use a common style only for the images the user asks it for.
- **Hands.** Keep them simple and natural; a different pose doesn't need a complicated gesture.

### The `modern` keyword

This is off by default. Use it only when the user's request uses `modern` to ask for fan art, or asks in other words for a character in present-day clothes; "modern" describing an art style, as in "modern anime", doesn't count. It applies to every image in that request, and never carries over to another request. It shows book characters of any gender as fan art, in present-day clothes and, unless the user wants another setting, a present-day place.

- **Still the same character.** Keep their canon looks at the story point the image is based on, such as their face, hair, build, apparent age, tattoos, scars and any non-human features. Choose clothes that suit their personality, age and interests, with nods to the book where they fit. Without `skimpy`, choose everyday clothes that aren't revealing.
- **Still spoiler-safe**, including the clothes, props, places, companions and nods to the book.
- **Not canon.** Include `modern` in the filename and in **Keywords**, and under **Depicts** write `modern fan art, not canon; appearance from <story point>`. List the clothes, place and other modern details under **Creative choices**, never in a profile. Don't use these images as references for the book's clothes, places or technology.
- **No real people or brands.** Don't base the character on a real person, such as an actor who played them, and don't add real brands or logos.

### The `skimpy` keyword

This is off by default. Use it only when the user puts the word `skimpy` in their request. It applies to every image in that request, but never carries over to another request, and earlier images or style preferences don't turn it on. It gives a woman a more revealing outfit, like a confident fantasy heroine's: for example a low neckline, bare shoulders, a bare midriff or a high slit.

- **Women only.** Everyone else in the image is dressed as usual. If the image has no woman it can apply to, say so and prepare it without the keyword.
- **Adults only.** Use it only if the book, up to the checkpoint, makes it clear that she is an adult, well past 18, at the moment depicted. The book doesn't have to state her age; clear evidence is enough, for example:
  - a stated age or decade, such as "in her thirties";
  - a timeline that puts her past 18, such as events she lived through as an adult years earlier;
  - children who are grown or nearly grown;
  - years of adult life behind her, such as a long career, a veteran's rank, a long reign, or a past marriage or widowhood;
  - adult-world roles that together leave no real doubt, such as a seasoned officer, a master of her trade, or a mother running a household.

  A single marker that a teenager could also have isn't enough on its own: being married, having a job or title, being called a woman, or counting as an adult in her culture. Don't use it if the book describes her as a girl, a teenager, a student or apprentice, young-looking or childlike, whatever her stated age, or if the evidence still leaves a real chance that she's under 18. Don't make her older to get around this, and don't judge her age from a picture. If it can't be used, say so without spoilers and offer the usual version. Otherwise, record the evidence under **Source-backed details**, say in the prompt that she is an adult woman, and give her a mature face and adult proportions.
- **Revealing, not explicit.** No nudity, see-through clothing, sexual acts or sexual poses, and no close-ups of her body. Give her a natural, confident pose, and make her face and character the focus. Don't use it for scenes of captivity, abuse, injury or grief.
- **No real people.** Don't base her on a real person, and don't use a photo of one as a reference picture.
- **Her world, her features.** Before designing the outfit, search the book, up to the checkpoint, for her other clothes and what people around her wear, and make those more revealing instead of inventing an unrelated costume; say which parts come from the book and which are invented. With `modern`, start from present-day clothes that suit her instead. Use materials and designs that suit the book's setting; leather, fur and armor don't suit every world. Keep her canon physical features; only the outfit may differ from the book's. List the outfit, the keyword and any difference from the book under **Creative choices**, never in her profile, and put `skimpy` in **Keywords**.
- **Refusals.** If an image generator refuses the prompt, tell the user. Don't reword it to get around the generator's rules.

### Character sheets

A character sheet shows how a character looks, the same way every time, so that later images can keep that look. Make sheets only when the user asks for them.

- **Model sheet.** One wide landscape image: front, three-quarter, side and back full-body views in a row, none of them cropped, and a larger face close-up on the right, on a plain, neutral background in soft, even light, in the style the user wants for the character. No text, labels, setting, props or other people. Every sheet uses this layout, whatever "Variety" says about composition. Name it `<entity>-model-sheet`, or `<entity>-<look>-model-sheet` once the character has more than one look.
- **Only their look.** Whatever a sheet shows ends up in every later image. Show what the book states for that look, and choose the rest, such as the face and the clothes' cut and colors, as for any image, but add no jewelry, marks or scars that neither the book nor the user gave the character. When you look at a sheet (section 3), also compare it with the profile: skin, eye and hair colors, canon clothes and jewelry, and left and right. If it needs another version, change one thing at a time.
- **Designing a character.** When the user asks for sheets of a character whose face isn't chosen yet (see "Faces" in "Several images at once"), make candidate sheets, as many as they ask for (three if they don't say), following "Several images at once". They differ only in their design: clearly different facial choices and, where the book leaves them open, clothes. The user keeps one, or two to mix, such as the face of 1 with the clothes of 3, which then become the reference pictures of one more sheet.
- **From a chosen face.** Once the face is chosen, make one sheet, with the image that shows the face as its reference picture. Say in the prompt to keep that face and hair exactly and to take nothing else from it, such as its pose, setting, light or colors. Name every detail that must differ from it, such as "grey eyes, not brown as in the reference": image tools follow a picture over words that disagree with it.
- **Looks.** A sheet shows one look, at the earliest story point by which the book has established everything it shows; that point is its **Depicts**, and the sheet can go with every image from then on. When the look changes later in the story, such as new clothes, scars or age, make a sheet for the new look, with the earlier one as the reference for what stays. A sheet made with `modern` or `skimpy` is a look of its own: attach it only to images made with the same keyword.
- **Expression sheet.** Only on request, once a model sheet is kept, with it as the reference picture: six head-and-shoulders portraits in two rows of three, with slightly different head angles: calm, smiling, laughing, angry, sad and surprised, unless the user wants others. One per face, named `<entity>-expression-sheet`.
- **Later images.** A look's newest model sheet decides the character's face, unless the user says otherwise. Attach it to images of that look, and the expression sheet when the face matters, unless either shows anything from after the image's moment. Say in the prompt that they are only for the character's appearance, not their layout, background or light, nor their style when the image is in another one. A detail that still comes out wrong can get an enlarged crop, from a kept image that has it right, as one more reference picture: make it with `image-tools crops` in the entity's `pics/refs/`, creating that folder if needed.

## 2. Prompt sidecar

Save the prompt in a Markdown sidecar next to the expected image, whoever will make it. Create it from the library root:

```shell
book-library sidecar new <entity folder> <name> --title "<short description>" --depicts "<story point>"
```

`<name>` is a descriptive name without a version, such as `valka-full-body`; the command adds the next version, fills in the header and prints the path. Add `--prompt-model "<model>"` only if you know it for certain (see below), `--keyword <keyword>` once for each keyword the image is made with, and `--codex` or `--agy` if you'll make the image with that tool (section 3), not for the manual page. Fill in the sections, then run `book-library sidecar check <sidecar>` and correct what it reports.

A sidecar looks like this:

```markdown
# Image prompt: <short description>

- Entity:
- Depicts: <the story point shown, e.g. volume 1 chapter 46; "current reading progress" if not earlier>
- Keywords: <none, or the keywords the image is made with, separated by commas, e.g. modern, skimpy>
- Reading progress at preparation: <copied from reading-progress.md, e.g. volume 1, chapter 72 (status: reading, updated 2026-11-07)>
- Prepared: <YYYY-MM-DD>
- Prompt model: <the model that prepared the prompt, or unknown>
- Image model: not supplied yet
- Cost: not supplied

## Source-backed details
- Detail the prompt uses — [Book title, chapter N]

## Inferences
- Inference and its supporting passage.

## Creative choices
- Details introduced to complete the image, not explicitly established by the book.

## Prompt
> Paste-ready image prompt goes here.

## Reference pictures
- None.

## Notes
- Any uncertainty, omitted detail, or continuity consideration.
```

- **Source-backed details** lists only the details the prompt uses. Other findings belong in the entity's profile, and a notable omission in **Notes**.
- **Reference pictures** lists the pictures sent with the prompt (step 8 of section 1), in the order they are attached, as ``1. `<path from the library root>`: what it's for; the story point it shows``, or `- None.`, with the reason if it helps. Exactly these pictures are sent. They must be in the library, so if the user wants to attach a picture from elsewhere, ask where to save it first, such as the entity's `pics/refs/`.
- **Keywords** lists the keywords the image is made with, or says `none`. Tools read this field, not the notes, to tell these images apart. If the user later says an image was made with a keyword it doesn't list, or without one it lists, correct it.
- **Reading progress at preparation** stays as recorded, even if the user reads further before the image is made or imported.
- **Prompt model:** write it only when you know for certain which model you are, with your reasoning effort if you know it; otherwise `unknown`.
- **Image model** and **Cost** describe the made image, and you can't see either. `--codex` and `--agy` fill them in; otherwise write them as the user or the tool gives them, at import or in a later conversation (a cost may be dollars, credits, or none for an image included in a subscription). Never guess the image model from the image or from what its generator usually uses.

The tools never change a sidecar after creating it, so keep it up to date yourself. When the user makes the image, assume they used the prompt unchanged, unless the page reports a changed prompt or they tell you about one. Then replace the prompt with the final one, or describe what they changed in **Notes**; if they can't give the final wording, keep the prepared prompt and say in **Notes** that the final prompt is unknown. Ask only when it's genuinely unclear, not as a routine confirmation.

## 3. Making the image with the manual page or a tool

First load the `image-making:generate-image` skill and follow it. It covers which tool to use, how many images to make, what they may cost, and what to do if a tool fails. If it isn't available, the image-making plugin, which book-companion needs, isn't installed: tell the user to install it with `/plugin install image-making@cheshire0xff`, and leave the sidecar ready.

1. Save the sidecar first. Once an image has been made from it, leave its prompt as it is, and put a changed prompt in a new version of the sidecar. To try the same prompt again, use the same sidecar until one of its images is imported; after that, make a new version with the same prompt.
2. Make the image from the sidecar's prompt, word for word, with its reference pictures in order. For the manual page, Codex and agy, run `book-library sidecar make` from the library root. It saves the image in `_incoming/images/`, named after the sidecar, and makes nothing if the sidecar has a problem, says that another tool makes the image, or already has an imported image; its message says what to do.
   - **The manual page:** `book-library sidecar make --tool manual <sidecar>`, which works as `image-tools manual` does. Run it in the background, and tell the user about the page, as "Manual page" in `generate-image` says. Write the image model and cost it reports into the sidecar, or `not supplied` for one the user left empty, and record a changed prompt as section 2 says. If the image came from a file, add `- Original image filename: <name>` to **Notes**. If nothing was saved, ask what they'd like to do.
   - **Codex:** `book-library sidecar make <sidecar>`, which runs Codex as `image-tools codex` does; allow up to 10 minutes. The sidecar must say that Codex makes the image (`sidecar new --codex`).
   - **agy:** `book-library sidecar make --tool agy <sidecar>`, which runs agy as `image-tools agy` does; allow up to 10 minutes. The sidecar must say that agy makes the image (`sidecar new --agy`).
   - **Another tool:** check the sidecar first with `book-library sidecar check`, then save the image unchanged in `_incoming/images/`, named after the sidecar with its own extension (`-take2`, `-take3` and so on if that name is taken; never overwrite a file). Write in **Image model** and **Cost** what the tool or the user reports, or `not reported (<tool>)`.
3. Look at the image and compare it with the prompt and any reference pictures, especially the canon details, left and right, hands, and any unwanted text. Give the user its path, say honestly what matches and what doesn't, and say where the sidecar is (and the profile, if you created or added to one).
4. Import it (section 4) once the user says they want it, or straight away if they already asked you to; choosing it on the manual page counts as wanting it. If they reject it, save it as a rejected image (section 5). Pointing out a flaw or asking for another version doesn't mean they reject it, so leave it where it is, and ask if it's unclear.

### Several images at once

A number of images in the request, as in `5 Valka skimpy`, means generating that many different images of that subject; a number that's part of something else, such as `chapter 46` or `v02`, doesn't count. Follow "Several images at once" in `image-making:generate-image`, which has you check that you can make them yourself before you research anything or write any files. Then:

1. **Plan.** Research the subject once, and read all its existing sidecars. Keep its canon details, the style and everything else the user asked for in every image, and vary what the book and the user leave open. Every image must differ from each of the others in at least three of these: story moment or setting, outfit, pose, expression, framing, lighting and colors; candidate sheets differ only in their design instead (see "Character sheets"). Don't repeat the subject's existing images either. Check the spoiler rules for each image's own story point.
2. **Faces.** For a character's face, follow what the user asks for. Otherwise, a face is chosen if they said which one to use, if a model sheet shows it (see "Character sheets"), if it's in the character's favorite image, or if the images in `pics/` that show the face (at least one) all use the same facial choices. Images still in `_incoming/images/` count only if the user chose one, and no face is chosen while they say they're still looking.
   - **No face chosen:** give each image clearly different facial choices, besides the three differences, so the user can pick one; keep canon features the same. If `pics/` already shows different faces, first ask whether to use one of them or try new ones.
   - **Face chosen:** use its facial choices, from that image's sidecar, in every prompt, and attach the image as a reference only if the user agrees (step 8 of section 1).
   - Never use an image from this set as a reference for another one in it.
3. **Keywords.** Any keywords in the request apply to all of its images. Check every rule for each image, and record the evidence in each sidecar; for example, every moment used for `skimpy` must be allowed. If a keyword can't be used for the whole set, ask before generating anything.
4. **Sidecars.** Give each image its own complete sidecar and prompt, created just before generating its image, so stopping early leaves none unused: `sidecar new --codex` (or `--agy` with agy) with `--set <N>/<M>`, such as `--set 2/5`.
5. **Choosing.** List the images in the overview in the same order. When you ask which ones stay, say that you'll import those and move the others to `_rejected/` with their sidecars, and that the user can add why, such as "keep 2 and 4, 1 has a weird hand"; reasons are optional, so don't ask for missing ones. Once they've clearly chosen, import the ones that stay (section 4), check them and don't renumber them. Then reject the others (section 5) instead of deleting them: only images made for this request, leaving the profile as it is. If the set stopped early and the user doesn't want to continue, delete the sidecars of images that weren't made, but keep one whose image may have been made and couldn't be found, and tell the user. If they want to decide later, leave everything where it is.

## 4. Importing a generated image

1. Look for new images in `_incoming/images/` only, never in the user's Downloads or other unrelated folders.
2. An image named after a sidecar (its base name, or that with `-take2` and so on) belongs to that sidecar; if several takes are waiting, or it's one of several made at once, import only what the user chose. An image with its own name, such as one saved there without the page, goes with a waiting sidecar or an entity only if its filename reasonably matches exactly one of them, for example by naming the character or their visible traits, and no other waiting image matches it: then use it without asking. Otherwise ask the user, and never decide by the image's look alone.
3. If there is no prompt sidecar, create one with `sidecar new`, and fill it only from what is actually known. Write `unknown` for the rest, including the reading progress and **Prepared** unless the user tells you, and `- Unknown.` under **Reference pictures**. Never make up the prompt: without one, write `> Unknown.`
4. If the user changed the prompt, record the final prompt they give you, or what they changed, as section 2 says.
5. Import it from the library root with `book-library sidecar import <sidecar>`, adding the image's path after the sidecar if it has its own name, or to choose one of several takes. It stores the image in `pics/` under the sidecar's name, as `library.toml` says if the library has one: an exact copy, or a converted one with the original kept in `_originals/`. For an image with its own name, add `- Original image filename: <name>` to **Notes**, and write in **Image model** and **Cost** if the user mentions them. If it says the sidecar already has an imported image, ask whether to give this one a new version of the sidecar; if it fails otherwise, don't move or rename the files by hand, and tell the user what it said.
6. If the entity still has no `description.md` and the sidecar lists source-backed details, create the profile from them and the sidecar's inferences, following "Entity profile" in section 1. Without such details, leave it missing; never write a profile from the image.
7. If the user asks for a new version, keep the earlier ones.
8. Don't edit, crop, re-encode or otherwise change the image yourself unless the user asks. Storing it in the format the settings choose is `sidecar import`'s job, not yours.

Then run `book-library check` and confirm it reports no problem for the image or its entity. Report where the image and sidecar now are, any profile you created, and anything left unresolved, such as a changed prompt whose final wording is unknown.

## 5. Rejected images

Rejected images and their prompts are kept in `_rejected/`, because they help improve the prompts and skills. Save one only once the user has clearly rejected it. If they ask you to delete it instead, follow step 6 of "Several images at once" in `image-making:generate-image`, and delete its sidecar only if no other image needs it.

Run this from the library root, once for each image:

```shell
book-library sidecar reject <sidecar>
```

- Give the image's path after the sidecar if it has its own name, or to choose one of several takes. For an image with its own name, first find which sidecar it belongs to, as in section 4; if it has none, leave it where it is and tell the user.
- Add `--reason "<reason>"` only if the user gave one, and keep to what they said; never guess it. Put flaws you noticed yourself in `--note "<note>"`.
- It saves the image and a copy of its sidecar, with the date, reason, note and skill version added, in a folder of their own in `_rejected/`. Then it removes the image from `_incoming/images/` and the sidecar from `pics/`, unless the sidecar has an imported image or other takes waiting. Add `--keep-sidecar` if the user wants to use the same prompt again, or if another image with its own name still belongs to the sidecar.
- It refuses imported images. Never touch Codex's or agy's originals.
- If it fails, don't move or delete the files by hand. If it says the image was already saved, or that the old files couldn't be removed, compare them with the saved copies (a saved sidecar ends with a **Rejection** section), tell the user what you found, and ask before removing anything.

### Learning from them

Look in `_rejected/` only when the user asks, such as to improve the prompts or this skill. Don't use it for continuity, variety or facts about the book.

- Follow the spoiler rules. Before reading a saved prompt's other sections or opening its image, compare its **Depicts** and **Reading progress at preparation** with the current reading progress. If either is later or unknown, for example during a reread, ask the user first.
- Compare each image with its prompt, and keep the user's reasons apart from the agent's notes. Look for the same problem in several images: one rejected image doesn't prove that its prompt is bad, and a missing reason says nothing about why it was rejected.
- The skill version is from when the image was rejected, so the prompt may have been written with an older one; check its **Prepared** date too.
- Suggest changes, and make them only if the user agrees. Skills may be shared, so don't put anything from the user's books or library in them.
