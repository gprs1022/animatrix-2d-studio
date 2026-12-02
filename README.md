# Animatrix 2D Studio

Render stories locally on Windows as vertical cutout animation. A model writes the scene JSON and a local host renders it. There is no model SDK, account or API key in the renderer. The included art depicts Tara and Bolt. Supply transparent PNGs and normalized mouth coordinates for your own characters.

## Windows setup

Tested with Python 3.13, desktop Windows PowerShell with System.Speech, installed speech voices and FFmpeg with libx264 and AAC. Use the project-local environment below if dependencies are missing. Installing requirements downloads packages, including the bundled FFmpeg executable. Confirm before downloading on another person's machine.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/studio.py voices
```

The examples below use `python` from the configured environment. With the local environment above, substitute `.\.venv\Scripts\python.exe`.

## Connect a model

A host supporting Agent Skills can load SKILL.md. Other hosts can give the model examples/request.json as its output format and pass the resulting JSON as UTF-8 to the local adapter. A chat-only model can generate the JSON for a person or local launcher to run. The model needs no direct shell access. Keep the executable, asset root and job directory under host control. Start a separate output directory per job.

```powershell
$env:PYTHONUTF8 = '1'
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding utf8 examples/request.json | python scripts/agent.py --out output/first
```

The sample uses an installed Windows voice by exact name. If needed, edit the voice field using the voices list. Choose `preview` for 360 × 640 or `final` for native 2160 × 3840, both at 24 fps. The adapter returns one JSON object with success, MP4, SRT and editable project paths, plus frame rate and frame count. Errors return a nonzero exit status and an error object. Progress uses standard error. For custom images pass `--assets PATH` and name sprite files relative to that folder. Keep local file paths and credentials out of prompts sent to external models. Cloud processing is optional and requires user approval.

## Edit the premium scene

See SKILL.md for the standalone two-character renderer, shot timeline, acting keys, mouth overrides and sound effects. The generic adapter uses the simpler cutout renderer. The reference premium scene is authored separately.

## License and scope

The MIT license covers the original project source, documentation and included character artwork. Python packages, FFmpeg builds, system fonts, installed speech voices and user-supplied media retain their respective terms. The source package contains no voice models, FFmpeg binaries or rendered voice recordings. Check the applicable voice and asset terms for your intended publication. CPU-only rendering has been tested on a Windows system with approximately 16 GB of installed memory. Actual 8 GB hardware acceptance is pending.

## Hindi voice selection

Open **Choose Hindi Voices.cmd** on Windows to audition nine offline Hindi character presets in three groups. Enter a Devanagari line, listen, open an editable project, select the character and save the assignment. Render that project with the existing preview or final command. The chooser supports standard project files, model-neutral requests and premium scene cast files. An existing project environment needs the additional espeakng-loader dependency in requirements.txt. These are formant-synthesized character styles. Child roles use synthetic pitch and timbre settings. Narration quality is best judged by audition.

## Neural Hindi casting

The voice picker lists Rohan and Pratham under पुरुष and Priyamvada under महिला. Their independent local Piper models take precedence in the picker. Earlier formant presets keep their original IDs and appear in explicitly synthetic groups, including child-character styles. Set a character voice or premium cast entry to `piper:rohan`, `piper:pratham` or `piper:priyamvada`. Preview and render synthesize the actual project dialogue locally.

For a new installation, install `piper-tts==1.8.0` in the renderer environment. With download approval, run `python scripts/neural_voices.py install piper:rohan piper:pratham piper:priyamvada` (about 190 MB of weights, plus the runtime). Pass individual IDs to install fewer voices. The installer pins a repository revision, checks the model SHA-256, and saves upstream model cards alongside weights. The source archive excludes weights. Pratham and Priyamvada cards list CC BY-NC-SA for training data. Rohan's cites the IIT Madras IndicTTS dataset license. Commercial publication rights have not been verified. See the [upstream Hindi voice cards](https://huggingface.co/rhasspy/piper-voices/tree/670c4b326e8dfbdbbe6c14a9c5f56d4bb93dcd05/hi/hi_IN).
