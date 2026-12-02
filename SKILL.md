---
name: animatrix-2d-studio
description: Turn stories and custom cutout characters into local narrated vertical MP4 animations on Windows, with selectable installed voices, audio-driven mouths and subtitles.
---

Run `python scripts/studio.py voices` from this skill folder. Match each character to an exact installed voice. Use Windows PowerShell, Python, Pillow, NumPy and imageio-ffmpeg. FFmpeg on PATH takes precedence over the bundled encoder. Ask before large downloads, system changes or cloud use.

Copy assets/demo to a working project. Adapt project.json to the user's story, splitting dialogue into timed scenes. Paths to transparent PNG character cutouts are relative to the project. Set mouth to the normalized x,y center within the untrimmed sprite. Use a mouthless drawing. Each scene shows one puppet. A separate narrator can speak while that puppet listens. Select a voice appropriate for the text and audition the preview.

Run `python scripts/studio.py preview PROJECT.json --out OUTPUT` for 360 × 640. Use `final` for an independent 2160 × 3840 pass at 24 fps. Both write a captioned MP4 and matching SRT. Keep output folders separate across concurrent jobs. Reuse the same output folder to reuse cached dialogue. Extend a scene or edit its line if speech overflows. Inspect playback and verify dimensions and frame count before delivery. To install the zipped skill, extract its named directory into the user's Codex skills folder when requested.

## Independently editable dialogue scene

Use assets/demo/first-light.json with scripts/scene.py for the two-character bell scene. From the skill folder run `python scripts/scene.py assets/demo/first-light.json preview --out OUTPUT`. Substitute `final` for native 4K. Exports are grouped by scene ID. Both modes use the same timeline, timed on twos at 24 fps. Voice synthesis is local. Choose exact installed names in cast.

Times are seconds. Shots contain start, camera scale, horizontal and vertical offset on a 360 × 640 design grid. Each character pose contains time, horizontal shift, vertical shift and arm lift (0 to 1), eased between keys. Bell keys contain time and swing angle in degrees. Each line has start, speaker, text and gain. Mouth cues come from speech energy and waveform crossings. To refine a syllable, add [start, end, shape] under the speaker in mouthOverrides. Shapes are rest, wide, round and open. Sound effect events specify start, gain and either tug or bell. Render a changed scene file alone to revise one performance.

## Model-neutral host integration

For hosts that call local tools, expose scripts/agent.py as a fixed process and pass UTF-8 JSON on stdin. See examples/request.json and README.md for the request and response contract, asset root and Windows setup. A chat-only model can produce the same JSON for a local operator. Keep downloads and cloud processing subject to user approval.

## Hindi voice casting

Open Choose Hindi Voices.cmd for grouped auditions, or run studio.py voices for IDs. Use a Hindi preset ID in a character voice or premium scene cast. Write spoken Hindi in Devanagari. Offer three male (hi:veer, hi:aman, hi:kabir), three female (hi:meera, hi:asha, hi:diya), and three synthetic child-character styles (hi:golu, hi:pihu, hi:chiku). All synthesize locally with eSpeak NG. For a softer deep narration audition Veer and Aman. These lightweight voices sound synthetic. Keep the existing Windows voice name when a project specifies one.

## Neural Hindi casting

The voice picker lists Rohan and Pratham under पुरुष and Priyamvada under महिला. Their independent local Piper models take precedence in the picker. Earlier formant presets keep their original IDs and appear in explicitly synthetic groups, including child-character styles. Set a character voice or premium cast entry to `piper:rohan`, `piper:pratham` or `piper:priyamvada`. Preview and render synthesize the actual project dialogue locally.

For a new installation, install `piper-tts==1.8.0` in the renderer environment. With download approval, run `python scripts/neural_voices.py install piper:rohan piper:pratham piper:priyamvada` (about 190 MB of weights, plus the runtime). Pass individual IDs to install fewer voices. The installer pins a repository revision, checks the model SHA-256, and saves upstream model cards alongside weights. The source archive excludes weights. Pratham and Priyamvada cards list CC BY-NC-SA for training data. Rohan's cites the IIT Madras IndicTTS dataset license. Commercial publication rights have not been verified. See the [upstream Hindi voice cards](https://huggingface.co/rhasspy/piper-voices/tree/670c4b326e8dfbdbbe6c14a9c5f56d4bb93dcd05/hi/hi_IN).
