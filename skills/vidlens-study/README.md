# vidlens-study

Lets an agent work with a video it cannot watch. A lecture, a talk or a tutorial goes in once; out comes a folder of text with the few images that matter: every spoken sentence with its time, matched with the frame that was on the screen at that moment. After that the agent searches and reads text, and opens the video again only for a detail.

- **Nothing written on the screen is lost.** One rule picks the frames: no writing may leave the screen before it is in a saved frame. A board that fills up over ten minutes is one image, taken when it is full. A page the teacher only scrolls past is kept too.
- **Handwriting becomes text you can search.** The last step belongs to agents: every image is read once and stored as text. Handwriting word for word, formulas as LaTeX, diagrams as Mermaid, charts and tables as Markdown.
- **Speech that survives bad recordings.** Common Whisper setups put a voice detector in front, which silently drops most of a lecture recorded through a laptop speaker. Here every second is decoded, the language is chosen for every half minute, and mixed Turkish-English lectures work.
- **It learns the terms of your video.** Once the images are read, the agent writes down the technical terms and the speech is recognised a second time with them. In a test that removed about four in ten of the misheard terms.
- **Straight to the moment.** A search hit names the frame that was on the screen, and `vidlens look VIDEO f012` shows that frame again from the video itself in about a second.
- **On your own computer.** Speech, frames and text recognition run locally on the graphics card. The only thing that reads your images is the agent you use.

## Language

The instructions are in English; the agent answers in your language. Turkish, English and the two mixed were tested. Spanish and Chinese are supported by the speech model but were never tried here.

## Requirements

- Linux and an NVIDIA graphics card with about 3 GB of free memory.
- `ffmpeg` and [`uv`](https://docs.astral.sh/uv/).
- About 5 GB of disk space, which `scripts/setup.sh` fills once: a Python environment with the GPU libraries, and the speech model [TheWhisper large-v3-turbo](https://huggingface.co/TheStageAI/thewhisper-large-v3-turbo) (CC BY 4.0), downloaded and converted.
- An agent that can look at images. With subagents it reads several shares of the images at once.

## Status

Built and measured on nine videos of 10 minutes to 2 hours: handwritten lectures on a tablet, slides, a class with an editor on the screen, and an edited YouTube video. On an RTX 2060 with 6 GB an hour of video takes 2 to 4 minutes, a busy 60 fps screen up to 9, and the reading by agents a few minutes more. An independent check of 30 random notes against their images found no serious error: one had a small mistake, and six did not say which other frame holds the rest of the writing, a rule that was then added. The measurements and how it works are in [references/how-it-works.md](references/how-it-works.md).

Not perfect: rare words are still misheard now and then, and one connection in a crowded circuit diagram can be read wrong. The skill tells the agent when to check the image or the video. A pointer or a gesture is not saved as a frame.

Never tried: macOS, Windows, AMD cards, a computer without a graphics card.

## Install

See the [installation guide](../../README.md#install) of this repository, with the skill name `vidlens-study`. For example, at user level for Claude Code:

```bash
npx skills add arda-tuz/public-skills --skill vidlens-study --agent claude-code --global
```

The agent runs `scripts/setup.sh` when the `vidlens` command is missing. You can also run it yourself; run it again after an update.

## Use

Give the agent a file or a link and say what you want:

```text
/vidlens-study Process lecture-07.mp4 and tell me which topics the teacher said would be in the exam.
```

Installed as a plugin, the command is `/vidlens-study:vidlens-study`. Results are kept in `~/.local/share/vidlens/library`, so the next question about the same video needs no processing, and `vidlens find all "words"` searches every video so far. The video file itself is never changed.

## License

MIT, see [LICENSE](LICENSE). The speech model has its own license, CC BY 4.0.
