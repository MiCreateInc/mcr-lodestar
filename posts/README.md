# How to post news

Every file in this folder becomes a post on the lab's [News page](https://micreateinc.github.io/mcr-lodestar/news.html). The newest three also show on the home page.

## Write a post

1. On this page, click **Add file → Create new file** (top right).
2. Name the file with the date and a few words, joined by dashes, ending in `.md`:
   `2026-12-18-new-volunteers.md`
   The date in the name is the date the post shows. Newest posts come first.
3. Write the **title on the first line**. On the next line, write the category (see below). Leave one blank line, then write the post. Leave a blank line between paragraphs.
4. Click **Preview** to check it, then **Commit changes… → Commit changes**.

The post is live on the site about two minutes later.

## Categories

Put one of these on the line right after the title. Visitors can filter the News page by category.

| Line to write | Use it for |
|---|---|
| `Category: News` | Announcements, updates and newsletters. Posts without a category line count as News. |
| `Category: Events` | Workshops, office hours and other events. Put the date, time and how to join in the post. |
| `Category: Hiring` | Open roles: board seats, interns and volunteer roles. Say how to apply. |
| `Category: Research` | Research and legal updates, such as new regulations. |

Example of the top of a post:

```
We're looking for a board member for technology and digital strategy
Category: Hiring

MiCreate is rebuilding an active, working board...
```

## Formatting

| You type | You get |
|---|---|
| `**important**` | **important** |
| `[MiCreate](https://www.micreate.org/)` | a link: [MiCreate](https://www.micreate.org/) |
| `- ` at the start of lines | a bullet list |
| `1. ` at the start of lines | a numbered list |
| `## ` at the start of a line | a subheading |
| `> ` at the start of a line | a quote |
| a YouTube link on a line by itself | the video, playable on the page |
| `Note: ` at the start of a line | a highlighted note box |
| `Button: [Go to MiCreate's website](https://www.micreate.org/)` on its own line | a button |

## Add a photo

1. In this folder, click **Add file → Upload files**, drag in the photo and click **Commit changes**.
2. In the post, put the photo on its own line: `![What the photo shows](photo-name.jpg)`

The words in the brackets are read aloud to people who use screen readers, so describe the photo.

## Change or remove a post

- **Change:** open the post file, click the pencil icon, edit, then **Commit changes**.
- **Remove:** open the post file, click **⋯** (top right) → **Delete file**, then **Commit changes**.

## Before you post

Everything in this folder is public, on GitHub and on the site.

- Don't name volunteers by their real names. Use their lab names, and only with their OK.
- Never include anything about survivors or program participants: no names, photos, stories or details that could identify someone.
- For a quick note to lab members, post in [Discussions → Announcements](https://github.com/MiCreateInc/mcr-lodestar/discussions) instead.

Anyone with write access to this repository can post. Others can suggest a post: GitHub offers **Propose changes** instead of **Commit changes**, and a maintainer reviews it first.
