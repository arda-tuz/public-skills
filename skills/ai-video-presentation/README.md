# ai-video-presentation

Turns webcam recordings of people presenting into a finished presentation video, for one speaker or a group. Nobody records their screen. Each speaker records only themselves, once, and the agent produces the picture: the right slide or the running application on screen for every sentence, the speaker's webcam with it, one sound level, and a measurement of the finished file against its plan.

- **It tells you first, then works.** Before anything is installed or built, the agent says how it would make this video: which look and what the viewer will see, what it cuts, where the webcam sits, how a demo is run and what that costs, each with the alternatives. It starts after your answer and then works unattended.
- **Two looks.** `guided` shows the slide with the title, the speakers, the sections and a clock beside it, in your project's colours; a pointer goes to what is being said and a frame is drawn around it. `plain` looks like a live screen recording: the slide fills the picture, the webcam lies over a corner, nothing is marked, and in a demo an ordinary mouse pointer moves like a hand. One project can have both, as two files.
- **It finds the parts in what was said.** Speech is recognised on your own computer, with a time for every word. The agent matches each recording to the run of show, cuts slips, repeated takes and dead air, and shortens long pauses. Speakers do not have to read word for word: the video follows what they said.
- **Your words stay yours.** A sentence a speaker chose to say is not removed without your word. The agent proposes it, with the sentence and the reason, and keeps a record of every such decision.
- **A live demo without a screen recording.** A browser is driven at the seconds the recorded voice talks about each thing: clicking, typing, choosing a file, scrolling, waiting for a result. It is rehearsed without the step that costs money or cannot be repeated, then run for real once. Sign-in values come from the environment and never reach the picture or a file.
- **Measured, not assumed.** The finished file is compared with its plan: length, loudness, every part's voice at its planned second, every mark and every demo step, the webcam picture. Sheets with one frame per part are written for a look by eye.
- **A time limit, under your control.** The video at its own speed is always built and kept. For a limit, an analysis lists the ways to get there with their numbers: one factor for everything, one pace for all speakers, only some parts faster, shorter pauses, less content, or a mix. Nothing is played faster before you have been told by how much, and a faster or shorter version is a second file beside the first.
- **Only the video.** It does not write the deck, the programme of the talk or the speakers' text. Those come from you, or from [`project-report-and-slide-creation`](../project-report-and-slide-creation), whose run of show it reads as it stands. That skill calls this one when you choose to deliver a talk as a video.

## Requirements

- From the system: `ffmpeg` and `ffprobe` (with the `atempo` filter for a faster copy), the Poppler tools (`pdftoppm`, `pdftotext`, `pdfinfo`), Node.js with `npm`, Python 3 with `numpy` and `Pillow`, `fontconfig`, and Chrome or Chromium.
- Installed by the skill's `scripts/setup.sh`, after you agree, into `~/.local/share/ai-video-presentation`: a Python environment with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and `playwright-core`, which drives the Chrome that is already on the computer. The recogniser downloads its model the first time it runs, about 3 GB for `large-v3`.
- An NVIDIA card is used for speech recognition and for the working copies when there is one. Without one the processor does the work, which takes longer.
- Memory: speech recognition on the processor takes about 3 GB, and a build renders several parts at a time. The skill runs one heavy step at a time; on a computer with little free memory, set `VIDEO_JOBS=2`.
- One video file per speaker with webcam picture and voice, all of that speaker's parts in one take, and the deck as a PDF.
- For a demo: the application runs in a browser page that this computer can open.

## Status

It grew out of one real group video with a live demo of a web application, and was run again on it: both looks were built and measured as planned, and so was a faster copy at a fixed length. A separate agent then made a video with the skill from its instructions alone, on a small one-speaker example; the six faults it found were fixed and tried again on that example. The opening message, in which the agent says how it would work and asks, was added last and tried with two fresh readers, on the first message only.

Everything ran on one Linux computer (Ubuntu 24.04, NVIDIA card). `setup.sh` also looks for Chrome where macOS keeps it, but nothing was run on macOS or Windows.

Never exercised: a changed marks file for a shorter cut (`marks-short.py`), the `--max` switch of the one-pace plan, leaving out whole parts and editing a cut list in the same shorter cut, and leaving out a part that comes before the demo. In the guided look, a video with one speaker and no sections leaves the column beside the picture rather empty.

When [`project-report-and-slide-creation`](../project-report-and-slide-creation) hands a talk over, its run of show loads here as it stands. No video has been built through that hand-over on a real project yet.

## Install

See the [installation guide](../../README.md#install) of this repository, with the skill name `ai-video-presentation`. For example, at user level for Claude Code:

```bash
npx skills add arda-tuz/public-skills --skill ai-video-presentation --agent claude-code --global
```

To have a talk prepared and then delivered as a video, install [`project-report-and-slide-creation`](../project-report-and-slide-creation) as well. Neither skill needs the other.

## Use

Put the recordings in a folder, as `raw/<speaker>.<extension>`, with the deck beside them, open the agent there and say what you want:

```text
/ai-video-presentation Make the video from our recordings and slides.pdf. Deniz has slides 1 to 4, Robin shows the demo.
```

Installed as a plugin, the command is `/ai-video-presentation:ai-video-presentation`. The agent looks at the folder, tells you how it would make the video and what it still needs, and waits for your answer. The finished file is `out/<name>-<style>.mp4` in that folder, and the working files stay in `work/`, so a later change costs only what it touches.

## License

MIT, see [LICENSE](LICENSE).
