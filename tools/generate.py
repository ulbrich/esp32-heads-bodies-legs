#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
"""Generate the picture of one animal with an image model through OpenRouter, from assets/PROMPT.md.
   uv run tools/generate.py ID [--n 2] [--model google/gemini-nano-banana-3] [--style FILE|none] [--dry-run]

Attaches preview/template.png (make preview) as the layout reference and assets/style/reference.png
(the chosen lion) as the style reference; --style picks another one, --style none sends none. Writes generated/ID-1.png, -2.png, ...
(gitignored); pick one and run make import IMG=generated/ID-1.png ID=ID.

The OpenRouter key comes from OPENROUTER_API_KEY or, if that is unset, the file .secrets/openrouter
(gitignored). It is never printed or written anywhere else."""
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "google/gemini-nano-banana-3"


def prompt_for(aid):
    """The prompt of assets/PROMPT.md with {ANIMAL} and {DETAILS} filled in for one animal."""
    md = (ROOT / "assets/PROMPT.md").read_text()
    body = md.split("## Prompt (copy from here)", 1)[1].split("\n---", 1)[0].strip()
    rows = dict(re.findall(r"^\| ([a-z]+) \| (.+?) \|$", md, re.M))
    if aid not in rows:
        sys.exit(f"no detail line for {aid} in the ANIMAL table of assets/PROMPT.md")
    names = {a["id"]: a["name"] for a in json.loads((ROOT / "assets/animals.json").read_text())["animals"]}
    text = body.replace("{ANIMAL} details", names[aid] + " details").replace("{ANIMAL}", names[aid].lower()).replace("{DETAILS}", rows[aid])
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text, flags=re.S)  # markdown bold means nothing to the model


def key():
    k = os.environ.get("OPENROUTER_API_KEY", "").strip()
    f = ROOT / ".secrets/openrouter"
    if not k and f.exists():
        k = f.read_text().strip()
    if not k:
        sys.exit("no OpenRouter key: set OPENROUTER_API_KEY or put it into .secrets/openrouter")
    return k


def data_url(path):
    return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode()


def main():
    args = sys.argv[1:]

    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return default

    n = int(opt("--n", "1"))
    model = opt("--model", DEFAULT_MODEL)
    style = opt("--style")
    ref = ROOT / "assets/style/reference.png"
    if style is None and ref.exists():
        style = str(ref)  # the chosen style (lion-3) goes with every request
    if style == "none":
        style = None
    dry = "--dry-run" in args
    args = [a for a in args if a != "--dry-run"]
    if len(args) != 1:
        sys.exit(__doc__)
    aid = args[0]
    text = prompt_for(aid)
    template = ROOT / "preview/template.png"
    if not template.exists():
        sys.exit("no preview/template.png: run make preview first")

    content = [{"type": "text", "text": text +
                "\n\nThe first attached image shows the layout: the round screen, the three parts and the "
                "neck and hip joins (red). Follow its proportions, not its colours or labels."}]
    content.append({"type": "image_url", "image_url": {"url": data_url(template)}})
    if style and not Path(style).expanduser().exists():
        sys.exit(f"no style picture {style}")
    if style:
        content[0]["text"] += (" The second attached image is the style reference: draw the new animal in "
                               "exactly the same style, outline, colouring and level of detail, but with the "
                               "build described above (visible neck, plain hip band, short arms, every part in "
                               "its own third), even where the reference differs: its mane over the shoulders "
                               "and its hands and tail at the hips are exactly what must not be copied.")
        content.append({"type": "image_url", "image_url": {"url": data_url(Path(style).expanduser())}})
    if dry:
        print(f"model {model}, {n} picture(s), attachments: template{', style ' + style if style else ''}\n")
        print(content[0]["text"])
        return

    out = ROOT / "generated"
    out.mkdir(exist_ok=True)
    k = key()
    written = 0
    for i in range(n):
        req = urllib.request.Request(URL, data=json.dumps({
            "model": model,
            "modalities": ["image", "text"],
            "messages": [{"role": "user", "content": content}],
            "image_config": {"aspect_ratio": "1:1"},
        }).encode(), headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json",
                              "X-Title": "heads-bodies-legs"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                resp = json.load(r)
        except urllib.error.HTTPError as e:
            sys.exit(f"OpenRouter answered {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")
        msg = (resp.get("choices") or [{}])[0].get("message", {})
        images = msg.get("images") or []
        if not images:
            print(f"  attempt {i + 1}: no picture came back; the model said: {(msg.get('content') or '')[:300]!r}")
            continue
        for img in images:
            url = img.get("image_url", {}).get("url", "")
            if not url.startswith("data:"):
                continue
            written += 1
            path = out / f"{aid}-{written}.png"
            path.write_bytes(base64.b64decode(url.split(",", 1)[1]))
            print(f"  {path.relative_to(ROOT)}")
        cost = resp.get("usage", {}).get("cost")
        if cost is not None:
            print(f"  attempt {i + 1}: {cost} credits")
    if not written:
        sys.exit("no pictures generated")
    print(f"next: make import IMG=generated/{aid}-1.png ID={aid}  (then make preview)")


if __name__ == "__main__":
    main()
