---
name: generate-image
description: "Use when the user wants you to make an actual image (generate, draw, paint or create a picture, illustration, wallpaper, portrait or fan art), to redraw a picture they give you, or to open a page where they bring back an image they made themselves, even if they don't name a tool. Also to make several images at once and let them choose which ones stay, or when they ask how much of their Codex or Antigravity (agy) limits is left. If a more specific skill covers the image, start there: for anything from a book in the user's library, that's book-images; for an image the user wants in their gallery, that's gallery. Not for writing only a prompt, nor for charts, diagrams or other graphics better made with code."
argument-hint: "<what the image should show, and optionally how many images, reference pictures and where to save them>"
---

# Generate Image

This skill makes images from finished prompts, one at a time: which tool to use, what that may cost, and what to do if it fails.

Other skills use it too. If one sent you here, follow both: that skill decides what the image shows, how to write its prompt, where it goes and how many images a request covers, and may allow another try. If they differ on anything else, follow the stricter rule.

## Rules

- **Tool:** use the tool the user chooses, such as agy (Antigravity). If they don't choose one, use Codex if they have it. Otherwise, for a single image, open the manual page (below), so they can make it in any image generator. Whenever the user makes the image, use the page: don't give them the prompt to paste instead. Never say you made an image when the user made it, or when you only wrote a prompt.
- **One image per request**, unless the user asks for more (see "Several images at once"). Don't make another or switch tools without asking, even when the image has mistakes or the run fails. Each run can use the user's limits, credits or money.
- **No unexpected costs:** don't use an API key, a paid image API or another image service unless the user explicitly asks for it and confirms the cost, not even when another tool fails.
- **No website automation:** don't use an image generator's website or a browser to submit prompts or download images.
- **What you send:** the prompt and any reference pictures go to the company that runs the tool. Keep personal details out of the prompt, and send only pictures the user chose or agreed to.
- **Refusals:** if the tool refuses the prompt, tell the user. Don't reword it to get around the tool's rules.

## The image-tools command

Codex, agy, the manual page, the numbered overview and the limits run through `image-tools`, from the cheshire-skills package. If it isn't found, tell the user, and offer to install the package with `uv tool install git+https://github.com/cheshire0xff/cheshire-skills`, which also installs the other cheshire-skills plugins' commands; run that only once they agree. If they'd rather not install anything, run a command once without installing it by putting `uvx --from git+https://github.com/cheshire0xff/cheshire-skills` before it. Otherwise always run the installed `image-tools`, never through `uvx`, which runs the version on GitHub instead.

## Steps

If another skill has its own command for this, use that command for steps 1 and 2.

1. Write the prompt in plain language, so it makes sense on its own, and say what each reference picture is for, in the order you attach them: the image tool gets nothing but the prompt and the pictures. Save only the prompt as a UTF-8 text file in a temporary folder.
2. Make the image with the chosen tool, using the prompt word for word. Save it where the user asks, or in their Pictures folder if they don't say. Never overwrite a file.
3. Look at the image. Compare it with the prompt and any reference pictures, and check left and right, hands, and any unwanted text. Give the user its full path, and say honestly what matches and what doesn't. If the command warned about the prompt (see "Prompt check"), tell the user.

If it fails, report the error and stop. Say so if it may still have made an image or used the user's limits, credits or money.

## Several images at once

When the user asks for a number of images, as in `5 wallpapers of a snowy forest`, that number is their OK for that many; if it's more than 10, confirm it first. An image with mistakes still counts. Do this only with a tool you can run yourself, since the manual page makes one image at a time, and never ask the user to make several images: it's too easy to mix up which image belongs to which prompt.

1. Before any other work, check that you can use the tool: `image-tools codex --check` or `image-tools agy --check`, neither of which makes an image. With another tool, check the way it allows, after getting the user's OK as "Another tool" says. If you can't use the tool, tell the user that making several images at once needs one you can run, and offer one image through the manual page instead. Passing the check doesn't mean that enough limits or credits are left.
2. Plan all the images before making any, so that each one is clearly different. Keep everything the user asked for in all of them, and vary what they left open; if they want the same prompt repeated, repeat it unchanged. Give each image its own new filename, in order.
3. Make them one after another, following the steps above. If one fails or is refused, stop, report what was made and what wasn't, and continue only if the user agrees. Don't ask them to make the remaining images themselves. If they don't want to continue, let them choose from the images that were made.
4. Make a numbered overview, which numbers the images in the order you list them:

   ```shell
   image-tools sheet --output <temporary folder>/<new name>.jpg <image 1> <image 2> ...
   ```

5. Give the user the overview's full path and a list with the same numbers: each image's path, what makes it different and anything wrong with it. Ask which ones stay, and say that you'll delete the others, or reject them if the skill that uses this one keeps rejected images. They can answer with numbers, such as "keep 2 and 4", or with "all", "none" or "decide later".
6. Delete the others only once the user has clearly chosen which ones stay; if they only say which ones they like, ask whether the rest should go. If the skill that uses this one keeps rejected images, follow its steps instead, and delete none. Otherwise, delete only images made for this request, and only after checking that an identical original still exists, such as the one Codex or agy keeps; if there isn't one, tell the user and ask again before deleting that image. Never delete Codex's or agy's originals.

## Codex

Codex's built-in image tool works with the user's ChatGPT login, without an API key. Each image uses their plan's Codex limits, and may use their credits once those run out. The prompt and pictures are sent to OpenAI, with Codex's usual context, such as the path of the temporary folder it runs in.

Allow up to 10 minutes:

```shell
image-tools codex <prompt file> --output <new file>.png
```

- Add `--reference <picture>` for each reference picture, up to 5, in the order the prompt mentions them. Give each one as it is, AVIF included; don't convert it yourself.
- It runs Codex once, saves an exact copy of its image, and prints the paths of the copy and of the original, which Codex keeps.
- If it says that Codex isn't installed or isn't signed in with ChatGPT, nothing was made or used. Don't install it or sign in; tell the user, and for a single image offer the manual page instead.
- If it times out, says `Codex failed`, or can't find Codex's session ID or exactly one image, Codex may still have made one. Look only in the folder the error names, or else for new files in `~/.codex/generated_images/` (or `$CODEX_HOME/generated_images/`). Other Codex sessions save there too, so don't assume a new image is this one.
- It doesn't report the image model or how much of the limits or credits an image used, so don't guess. `image-tools quota` shows how much is left (see "Limits").

## agy (Antigravity)

Antigravity's built-in image tool works with the Google account that the Antigravity CLI, `agy`, is signed in with, without an API key. Use it only when the user chooses it. Each image uses that account's Antigravity limits, which agy's text models share, and its AI credits only if the user turned on AI credit overages. The prompt and pictures are sent to Google.

Allow up to 10 minutes:

```shell
image-tools agy <prompt file> --output <new file>.png
```

- Add `--reference <picture>` for each reference picture, up to 3, in the order the prompt mentions them. Give each one as it is, AVIF included.
- It runs agy once, saves an exact copy of its image with the image's own extension (usually `.jpg`) in place of `.png`, and prints the paths of the copy and of the original, which agy keeps. Its images take the aspect ratio the prompt asks for, at about one megapixel, such as 1344×756, whatever resolution the prompt asks for.
- If it says that agy isn't installed or isn't signed in, nothing was made or used. Don't install it or sign in; tell the user, and for a single image offer the manual page instead.
- If it times out, says `agy failed`, or can't find exactly one image, agy may still have made one. Look only in the folder the error names, or else for new folders in `~/.gemini/antigravity-cli/brain/`. Other agy sessions save there too, so don't assume a new image is this one.
- It doesn't report the image model or how much of the limits or credits an image used, so don't guess. `image-tools quota` shows how much is left (see "Limits").

## Prompt check

After Codex or agy makes an image, the command checks in the tool's log that its image tool got the prompt unchanged. If it warns that the prompt was different, showing the differences line by line (`-` for the prompt sent, `+` for what the image tool got), or that it couldn't be checked, the image is still saved. Tell the user, show them the differences, and don't make the image again unless they ask.

## Limits

When the user asks how much of their Codex or Antigravity limits is left, run `image-tools quota`, or `image-tools quota --tool codex` or `--tool agy` for one tool, and give them the table it shows. It uses none of the limits. Run it only when the user asks. It doesn't say how much one image used: running it before and after an image shows roughly how much, but other sessions use the same limits.

## Manual page

The user makes the image in any image generator, and brings it back to a page in their browser. The page and the command send nothing anywhere, and cost nothing beyond what the user's own generator does.

Run it in the background, because it waits until the user finishes on the page, for up to two hours:

```shell
image-tools manual <prompt file> --output <new file>.png
```

- Add `--reference <picture>` for each reference picture, in the order the prompt mentions them, AVIF ones as they are. The page shows each one with a button that copies it.
- It opens the page in the user's browser and prints its address. Tell the user the page is open, and give them the address in case no tab appeared. Then wait for the command to finish; don't check on it in the meantime.
- It saves the image unchanged, with its own extension, and never overwrites a file. It prints `Saved:` with the path, `From:` with where the image came from, and `Image model:`, `Cost:` and `Changed prompt:` for what the user filled in. If the user cancels on the page or the time runs out, it says `No image saved`.

## Another tool

Use another tool only if the user chooses it, and use it the way they tell you.

- Before its first image, tell the user what will be sent and where, and what it may cost, as far as you know. Go ahead only once they agree. Ask before installing anything, and never save credentials in a project or library.
- Send only the prompt and the pictures they agreed to. Save the image unchanged, with its own file extension.
