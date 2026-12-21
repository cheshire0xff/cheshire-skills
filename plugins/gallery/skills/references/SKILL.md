---
name: references
description: "Use when the user has a folder of pictures of a character, such as screenshots of a canon one, and wants model sheets or expression sheets made from them for their gallery, or wants such pictures sorted by look. Not for an ordinary gallery image of the character: the gallery skill makes that, with the sheets this skill made as its reference pictures. Not for the book library: book-images makes sheets of a book's characters from the book."
argument-hint: "<the character, and where their pictures are>"
---

# References

Turns a pile of pictures of a character into a few clean sheets, which later gallery images use as reference pictures. Follow the `gallery` skill for everything else: the gallery's `AGENTS.md`, sidecars, making, importing and rejecting images.

## 1. Sort the pictures

- Keep every picture, in `_references/<collection>/<subject>/<look>/`: one folder per look, an outfit or a form, such as `ball-gown` or `demon`, and `other/` for the rest. Keep their own filenames, and never delete one.
- Screenshots aren't the user's to publish. `gallery export` leaves `_references/` out; if the gallery is in Git, suggest ignoring it too.

## 2. Describe the look

Draft the subject's `description.md` from the pictures: the base look (face, eyes, hair, build) and a short section per look. Zoom in on the face first: eye colour, the whites of the eyes and eyebrow colour are easy to misread in small or dark frames. Leave out what isn't part of the design, such as wounds, dirt, glows and lighting. Write only what the user confirms.

## 3. One reference picture per look

Choose 3–4 frames that show the look best (front, three-quarter, back, face) and put crops of them side by side in `_references/<collection>/<subject>/sheets/<look>.png`:

```shell
image-tools crops --output <sheet>.png <picture>:<left>,<top>,<right>,<bottom> ...
```

A detail that keeps coming out wrong, such as the eyes, gets its own enlarged crop as a second reference picture.

## 4. Model sheets

If the series' own model sheet of a look exists, use it instead of making one: keep a copy in `sheets/` cropped free of text and logos, and name it in that look's section of the description.

Otherwise make one per look, named `<subject>-<look>-model-sheet`, with that look's reference picture. Keep the prompt short, since the picture carries the design. It says:

- "a character model sheet of the woman in the reference picture, wearing <look>, matching her design exactly";
- the layout: front, three-quarter, side and back full-body views and a larger face close-up, on a plain background, no text;
- only the details the pictures show poorly or the tool got wrong, such as "black where the whites of the eyes would be, never white";
- the gallery's style and rules, and "use the reference only for her design, not its lighting or colour grading".

Fix one thing per version. Once wording fixes a detail the looks share, use it in every look's prompt.

## 5. Expression sheets

One per face, not per outfit: looks that share a face share a sheet, and a form that changes the face (such as a demon form) gets its own. Name it `<subject>-expression-sheet` or `<subject>-<form>-expression-sheet`, and make it once that look's model sheet is kept, with the model sheet as its reference picture.

Six head-and-shoulders portraits in two rows of three, with slightly different head angles: a sly smirk, laughing, furious, cold contempt, surprise and a seductive smile, unless the user wants others. Use the same six for every face, so the sheets compare. Repeat any hard detail for the hardest expression, such as dark sclera "even wide-eyed".

## 6. Later images

The kept model and expression sheets, and official model sheets the description names, are the subject's reference pictures from then on, as the `gallery` skill says. The other pictures in `_references/` are only for making or redoing a sheet.
