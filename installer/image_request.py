"""Build the same direct image request for keyless preview and paid dispatch."""
import argparse
import base64
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

from .image_format import check_raster


@dataclass
class Plan:
    operation: str
    settings: dict
    inputs: dict
    outputs: list[str]
    partials: list[str]
    directory: os.stat_result

    def preview(self):
        return {"operation": self.operation, "settings": self.settings, "project_access": "unchecked",
                "image_count": len(self.inputs.get("images", [])), "outputs": self.outputs, "partials": self.partials}


def validate(opts):
    fmt = opts.output_format
    for model in (opts.model, opts.svg_model):
        if model is not None and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}", model):
            raise ValueError("Check the selected model ID.")
    if opts.model.startswith("dall-e"):
        raise ValueError("Retired DALL·E models are unsupported.")
    legacy = re.match(r"gpt-image-(1(?:\.5)?|2)(?:-|$)", opts.model)
    if legacy and (fmt in ("gif", "svg") or opts.quality in ("max", "xhigh") or opts.complexity
                   or legacy[1] == "2" and opts.background == "transparent"):
        raise ValueError("Check the selected generation of GPT Image against the required settings.")
    if opts.background == "transparent" and fmt not in ("png", "webp"):
        raise ValueError("Transparency requires PNG or WebP.")
    if opts.output_compression is not None and (fmt not in ("jpeg", "webp") or not 0 <= opts.output_compression <= 100):
        raise ValueError("Use compression 0 to 100 for JPEG or WebP only.")
    if opts.partial_images is not None and not opts.stream:
        raise ValueError("Partial images require streaming.")
    if opts.stream and (fmt in ("svg", "gif") or opts.n != 1):
        raise ValueError("This client streams one PNG, JPEG or WebP per request.")
    if fmt == "svg" and opts.n != 1:
        raise ValueError("Request one SVG at a time.")
    if (opts.svg_model and fmt != "svg") or (opts.svg_reasoning_effort and not opts.svg_model):
        raise ValueError("Check SVG output and author model selection.")
    if fmt != "gif" and (opts.frame_count or opts.frame_duration_ms is not None):
        raise ValueError("Frame options require GIF output.")
    if opts.frame_duration_ms is not None and not 20 <= opts.frame_duration_ms <= 2000:
        raise ValueError("Use GIF frame durations from 20 to 2000 milliseconds.")
    if opts.size == "auto":
        return
    if not re.fullmatch(r"[1-9][0-9]{0,3}x[1-9][0-9]{0,3}", opts.size):
        raise ValueError("Use auto or WIDTHxHEIGHT in pixels.")
    w, h = map(int, opts.size.split("x"))
    orientation = "square" if w == h else "landscape" if w > h else "portrait"
    if opts.orientation and opts.orientation != orientation:
        raise ValueError("The size conflicts with the requested orientation.")
    if w % 16 or h % 16 or max(w, h) > 3840:
        raise ValueError("Use multiples of 16 up to 3840 for each edge.")
    if fmt != "gif" and (max(w, h) > 3 * min(w, h) or not 655360 <= w*h <= 8294400):
        raise ValueError("Check the image pixel count and aspect ratio.")
    if legacy and legacy[1] != "2" and opts.size not in ("1024x1024", "1536x1024", "1024x1536"):
        raise ValueError("The selected model requires a standard image size.")


def read_input(home, path, limit):
    protected = (home / ".env", home / ".private/images.env", home / "auth.json")
    path = path.resolve(strict=True)
    if path.is_relative_to(home / ".private") or not path.is_file():
        raise ValueError("Choose a regular task-owned input outside the private directory.")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or any(item.exists() and os.path.samestat(info, item.stat()) for item in protected)):
            raise ValueError("Keep private files and their links out of the image request.")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Reduce the image request input size.")
    return data


def prepare(home, args):
    parser = argparse.ArgumentParser(prog="direct", allow_abbrev=False)
    parser.add_argument("operation", choices=("generate", "edit"))
    parser.add_argument("--model", required=True)
    prompt = parser.add_mutually_exclusive_group(required=True)
    prompt.add_argument("--prompt-file", type=Path)
    prompt.add_argument("--prompt", help="use only for synthetic nonsecret text")
    parser.add_argument("--image", type=Path, action="append", default=[])
    parser.add_argument("--orientation", choices=("square", "landscape", "portrait"))
    parser.add_argument("--background", choices=("auto", "opaque", "transparent"))
    parser.add_argument("--output-compression", type=int)
    parser.add_argument("--moderation", choices=("low", "auto"))
    parser.add_argument("--stream", action="store_true", default=None)
    parser.add_argument("--partial-images", type=int, choices=range(4))
    parser.add_argument("--frame-count", type=int, choices=range(2, 17))
    parser.add_argument("--frame-duration-ms", type=int)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--quality", choices=("auto", "low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--complexity", choices=("low", "medium", "high"))
    parser.add_argument("--output-format", default="png", choices=("png", "jpeg", "webp", "svg", "gif"))
    parser.add_argument("--n", type=int, default=1, choices=range(1, 11))
    parser.add_argument("--size", default="auto")
    parser.add_argument("--svg-model")
    parser.add_argument("--svg-reasoning-effort", choices=("none", "minimal", "low", "medium", "high", "xhigh", "max"))
    opts = parser.parse_args(args)
    prompt = opts.prompt if opts.prompt is not None else read_input(home, opts.prompt_file, 128000).decode()
    if opts.orientation and opts.size == "auto":
        opts.size = {"portrait": "1024x1536", "landscape": "1536x1024", "square": "1024x1024"}[opts.orientation]
    validate(opts)
    if not prompt.strip() or len(prompt) > 32000:
        raise ValueError("Provide a nonempty prompt of up to 32,000 characters.")
    settings = {key: value for key, value in vars(opts).items()
                if value is not None and key not in ("operation", "prompt_file", "prompt", "orientation",
                                                 "image", "out", "svg_model", "svg_reasoning_effort")}
    if opts.svg_model:
        settings["svg"] = {"model": opts.svg_model}
        if opts.svg_reasoning_effort:
            settings["svg"]["reasoning"] = {"effort": opts.svg_reasoning_effort}
    out = opts.out
    outputs = [str(out)] if opts.n == 1 else [
        str(out.with_stem(f"{out.stem}-{i + 1}")) for i in range(opts.n)]
    partials = [str(out.with_stem(f"{out.stem}-partial-{i + 1}")) for i in range(opts.partial_images or 0)]
    suffix = out.suffix.lower()
    if suffix != "." + opts.output_format and not (suffix == ".jpg" and opts.output_format == "jpeg"):
        raise ValueError("Match the output suffix to the requested format.")
    directory = out.parent.stat()
    if (not stat.S_ISDIR(directory.st_mode) or out.resolve().is_relative_to(home / ".private")
            or any(os.path.lexists(path) for path in outputs + partials)):
        raise ValueError("Use fresh output names in an existing staging directory.")
    inputs = {"prompt": prompt}
    if opts.operation == "edit":
        if not 1 <= len(opts.image) <= 16:
            raise ValueError("Provide 1 to 16 local raster inputs for an edit.")
        settings["store"] = False
        inputs["images"] = []
        for path in opts.image:
            fmt = path.suffix.lower().lstrip(".")
            if fmt == "jpg":
                fmt = "jpeg"
            if fmt not in ("jpeg", "png", "webp"):
                raise ValueError("Use PNG, JPEG or WebP edit inputs.")
            data = read_input(home, path, 15 * 1024 * 1024)
            check_raster(fmt, data)
            url = f"data:image/{fmt};base64," + base64.b64encode(data).decode()
            if len(url) > 20971520:
                raise ValueError("Reduce the edit input to fit a 20 MiB data URL.")
            inputs["images"].append({"image_url": url})
    elif opts.image:
        raise ValueError("Use edit for reference images.")
    return Plan(opts.operation, settings, inputs, outputs, partials, directory)
