"""Model-neutral local adapter. One UTF-8 JSON request in, one JSON result out."""
import argparse
import contextlib
import json
import subprocess
import sys
from pathlib import Path

from studio import FPS, render


def run(request, assets, out):
    if not isinstance(request, dict):
        raise ValueError("Expected a JSON object")
    mode = request.get("mode")
    if mode not in ("preview", "final"):
        raise ValueError("mode must be preview or final")
    project = request["project"]
    cast = project["characters"]
    scenes = project["scenes"]
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Provide at least one scene")
    for scene in scenes:
        speaker = cast[scene["speaker"]]
        puppet = cast[scene.get("puppet", scene["speaker"])]
        sprite = (assets / puppet["sprite"]).resolve()
        if not sprite.is_relative_to(assets) or not sprite.is_file():
            raise ValueError("Each sprite must be a file inside the selected asset folder")
        if not scene["text"].strip() or not speaker["voice"].strip():
            raise ValueError("Each line needs text and an installed voice")
        if scene["seconds"] <= 0 or round(scene["seconds"] * FPS) < 1:
            raise ValueError("Scene duration must be positive")
        puppet["sprite"] = str(sprite)
    out.mkdir(parents=True,exist_ok=True)
    # Save the editable project in the caller-selected job directory.
    project_path = out / "project.json"
    project_path.write_text(json.dumps(project,ensure_ascii=False,indent=2),encoding="utf-8")
    with contextlib.redirect_stdout(sys.stderr):
        render(project_path, out, mode == "preview")
    return {"ok":True, "video":str(out/(mode+".mp4")), "subtitles":str(out/(mode+".srt")),
            "project":str(project_path), "fps":FPS, "frames":sum(round(s["seconds"]*FPS) for s in scenes)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets",type=Path,default=Path(__file__).resolve().parents[1]/"assets/demo")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    try:
        result=run(json.loads(sys.stdin.buffer.read().decode("utf-8-sig")),args.assets.resolve(),args.out.resolve())
    except (KeyError, ValueError, OSError, TypeError, RuntimeError, subprocess.CalledProcessError) as error:
        print(json.dumps({"ok":False,"error":str(error)}))
        sys.exit(1)
    print(json.dumps(result))
