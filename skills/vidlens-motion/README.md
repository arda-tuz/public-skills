# vidlens-motion

Lets an agent take an animation, a game scene, an effect or a piece of UI motion apart, so that it can be rebuilt with the same timing, weight and feel. Agents read single pictures well and motion badly: how long, how fast, on which frame, along which curve. This skill measures that and hands it over as text, numbers, curves and pictures.

- **What makes a hit feel like a hit.** Hit stop, screen shake with its strength and fade, flashes, impact frames, cuts, pauses, and whether something is animated on ones, twos or threes, each with its frame number.
- **Curves you can use as they are.** Motion comes out as easing (cubic-bezier), spring (stiffness and damping), gravity or a repeating cycle.
- **It follows things.** One box around a character or an object gives its path, stretch and squash, turn and key poses. For human-like characters it adds arms and legs, joint by joint, in every frame.
- **The camera, or an honest "unknown".** Pan, zoom and roll are given only when all parts of the picture agree on them. With scrolling layers or a camera that turns through a 3D scene it says so instead of inventing a number.
- **What is said counts too.** People often explain how an animation was made. With [`vidlens-study`](../vidlens-study) installed, every spoken word comes with its frame number.
- **Original beside rebuild.** `compare` shows which events, colours, light and camera moves of a rebuild are off, and draws the strongest and the worst moments of both side by side.
- **Never a limit.** The skill tells the agent to leave its commands and go its own way, up to reading every single frame, whenever look or feeling are not fully captured.

It explains the video and stops there. It builds nothing in Blender, Unity or any other tool; the output is meant to be handed to whatever does.

## Language

The instructions are in English; the agent answers in your language.

## Requirements

- Linux, `ffmpeg` and [`uv`](https://docs.astral.sh/uv/).
- About 5 GB of disk space, which `scripts/setup.sh` fills once: a Python environment with the GPU libraries, and the models [SAM 2.1 tiny](https://huggingface.co/facebook/sam2.1-hiera-tiny) and [ViTPose+ base](https://huggingface.co/usyd-community/vitpose-plus-base) (both Apache 2.0).
- An NVIDIA graphics card with about 1 GB of free memory for following objects. Without one that part runs on the processor, many times slower; the rest needs no graphics card.
- [`vidlens-study`](../vidlens-study) for what is said in a video. Optional.
- An agent that can look at images.

## Status

Tested against the same agent with only `ffmpeg` and Python, mostly one trial per scene:

| Task | Result |
|---|---|
| Facts from a narrated making-of | score 1.00 instead of 0.72, at under half the cost |
| Arm and leg positions of a running soldier over 14 frames | 2.7 times faster, about the same accuracy |
| Rebuilding three game scenes, judged blind | 4 of 6 verdicts for the rebuild made with the skill, 2 against; 15 to 35 % more time, 30 to 50 % more cost |
| Rebuilding a single hit | equal |
| Simple UI motion, a short question about a few frames | no gain; looking at a few frames is quicker |

So it is a clear gain for measuring and for reaching what is said, and a check on quality when a scene is rebuilt. A general gain in likeness is not proven, and one of the three scenes was also used while the skill was being improved. Elbow angles are the weakest measurement: 12 degrees off in the middle case and 40 in one frame of ten.

Never tried: macOS, Windows, AMD cards.

## Install

See the [installation guide](../../README.md#install) of this repository, with the skill name `vidlens-motion`. For example, at user level for Claude Code:

```bash
npx skills add arda-tuz/public-skills --skill vidlens-motion --agent claude-code --global
```

The agent runs `scripts/setup.sh` when the `vidlens-motion` command is missing. You can also run it yourself; run it again after an update.

## Use

Give the agent a clip or a link and say what you want:

```text
/vidlens-motion Take the sword hit at 0:12 of clip.mp4 apart so that I can rebuild it with the same impact.
```

Installed as a plugin, the command is `/vidlens-motion:vidlens-motion`. Results are kept in `~/.local/share/vidlens-motion/library`, one folder per clip. The video itself is never changed or deleted, and every result names its frames.

## License

MIT, see [LICENSE](LICENSE). The two models have their own license, Apache 2.0.
