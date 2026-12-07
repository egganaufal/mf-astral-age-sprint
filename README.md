# Astral Age Sprint

[![make.fun bounty](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/egganaufal/mf-astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/egganaufal/mf-astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical pilot for an 80s New Age space magic fantasy series: a hooded traveller crosses a nebula sky, a sigil portal, a crystal cavern and chrome geometry, casts a spell, reads a constellation, faces a ringed planet, and ends holding a small star. Written for [make.fun](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)'s "Astral Age Sprint: One Minute of Star Magic" bounty.

Every frame is drawn from scratch by `generate_video.py` (PIL + numpy, no borrowed footage, art, music or characters) and the soundtrack is synthesized in the same script. The judge sees only the 8-still sheet `keyframes.jpg`, made from `video.mp4` with the exact ffmpeg commands from the competition brief.

## Run it

```sh
python3 generate_video.py   # renders video.mp4 (720x1280, 24 fps, 60 s)
```

`main.py` copies `keyframes.jpg` to `/output/entry.png`.

<sub>Entered on [make.fun](https://make.fun/?ref=bgcz4w0h&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
