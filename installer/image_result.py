"""Receive a direct response privately and retain only recognized evidence."""
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from .image_amount import reported_usd, response_decimal
from .image_format import check_gif, check_raster, check_svg
from .image_http import known_error


def model_id(value):
    if isinstance(value, str) and re.fullmatch(r"(?:gpt-|o[0-9])[a-zA-Z0-9._-]{1,120}", value):
        return value


def tokens(raw):
    if not isinstance(raw, dict):
        return {}
    fields = ("input_tokens", "output_tokens", "total_tokens", "reasoning_tokens", "text_tokens", "image_tokens")
    return {key: raw[key] for key in fields if type(raw.get(key)) is int and raw[key] >= 0}


def evidence(response):
    result = {}
    status = response["http_status"]
    if type(status) is not int or not 100 <= status <= 599:
        raise ValueError
    result["http_status"] = status
    if status != 200:
        if status >= 400 and (error := known_error(response.get("error"))):
            result["error"] = error
        return result
    result["model"] = model_id(response.get("model"))
    count = response.get("returned_count")
    if type(count) is int and 0 <= count <= 10:
        result["returned_count"] = count
    for name, choices in (("output_format", ("png", "jpeg", "webp", "svg", "gif")),
                          ("quality", ("low", "medium", "high", "xhigh", "max")),
                          ("background", ("transparent", "opaque"))):
        if response.get(name) in choices:
            result[name] = response[name]
    if isinstance(response.get("size"), str) and re.fullmatch(r"[1-9]\d{0,3}x[1-9]\d{0,3}", response["size"]):
        result["size"] = response["size"]
    if hint := reported_usd(response.get("reported_cost_usd")):
        result["reported_cost_usd"] = hint
    for name in ("usage", "svg_usage"):
        raw = response.get(name)
        counts = tokens(raw)
        if name == "svg_usage" and isinstance(raw, dict):
            author = model_id(raw.get("model"))
            if counts or author:
                counts["model"] = author
        if counts:
            for field in ("input_tokens_details", "output_tokens_details"):
                if details := tokens(raw.get(field)):
                    counts[field] = details
            result[name] = counts
    return result


def publish(plan, name, image):
    path = Path(name)
    directory = os.open(path.parent, os.O_DIRECTORY)
    try:
        if not os.path.samestat(plan.directory, os.fstat(directory)):
            raise ValueError
        fd = os.open(path.name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=directory)
        with os.fdopen(fd, "wb") as stream:
            stream.write(image)
    finally:
        os.close(directory)


def check_model(requested, reported):
    if reported is not None and not re.fullmatch(re.escape(requested) + r"(?:-\d{4}-\d\d-\d\d)?", reported):
        raise ValueError


def decode(settings, response, item, key):
    check_model(settings["model"], response.get("model"))
    if "svg" in settings and isinstance(response.get("svg_usage"), dict):
        check_model(settings["svg"]["model"], response["svg_usage"].get("model"))
    for field in ("output_format", "quality", "size", "background"):
        if (field in response and settings.get(field, "auto") != "auto"
                and response[field] != settings[field]):
            raise ValueError
    image = base64.b64decode(item["b64_json"], validate=True)
    if key.encode() in image:
        raise ValueError
    fmt = settings["output_format"]
    if fmt == "svg":
        check_svg(image)
    else:
        if fmt == "gif":
            size, alpha = check_gif(image, settings), False
        else:
            size, alpha = check_raster(fmt, image)
        if settings.get("background") == "transparent" and not alpha:
            raise ValueError
        if settings["size"] not in ("auto", size) or response.get("size", size) != size:
            raise ValueError
    return image


def events(stream):
    data = []
    for line in stream:
        line = line.rstrip(b"\r\n")
        if line.startswith(b"data:"):
            data.append(line[5:].lstrip(b" "))
        elif not line and data:
            payload = b"\n".join(data)
            if payload == b"[DONE]":
                return
            yield json.loads(payload, parse_float=response_decimal)
            data = []
    if data:
        raise ValueError


def receive(plan, stream, key):
    if not plan.settings.get("stream"):
        return json.load(stream, parse_float=response_decimal)
    prefix = "image_generation" if plan.operation == "generate" else "image_edit"
    complete = None
    for event in events(stream):
        if complete is not None:
            raise ValueError
        if event["type"] == prefix + ".completed":
            complete = event
        elif event["type"] == prefix + ".partial_image":
            i = event["partial_image_index"]
            if type(i) is not int or not 0 <= i < len(plan.partials):
                raise ValueError
            publish(plan, plan.partials[i], decode(plan.settings, event, event, key))
        else:
            raise ValueError
    if complete is None:
        raise ValueError
    return complete | {"data": [complete]}


def dispatch(plan, slot, key, record):
    body = json.dumps(plan.settings | plan.inputs).encode()
    client = Path(__file__).with_name("image_http.py")
    status = None
    error = {}
    try:
        with subprocess.Popen([sys.executable, "-I", "-S", client, plan.operation],
                              env={"OPENAI_API_KEY": key}, pass_fds=(slot.fileno(),),
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
            with child.stdin:
                child.stdin.write(body)
            status = int(child.stdout.readline())
            if status != 200:
                if 100 <= status <= 599:
                    report = evidence({"http_status": status, "error": json.loads(child.stdout.read() or b"{}")})
                    if key in json.dumps(report):
                        report.pop("error", None)
                    error = report.get("error", {})
                    record(report)
                raise ValueError
            response = receive(plan, child.stdout, key)
        data = response.get("data")
        report = evidence(response | {"http_status": status, "reported_cost_usd": response.get("cost_usd"),
                                      "returned_count": len(data) if isinstance(data, list) else None})
        if key in json.dumps(report):
            raise ValueError
        record(report)
        if child.returncode or len(response["data"]) != len(plan.outputs):
            raise ValueError
        images = [decode(plan.settings, response, item, key) for item in response["data"]]
        for path, image in zip(plan.outputs, images, strict=True):
            publish(plan, path, image)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        issue = "Check direct image delivery"
        if status is not None and 100 <= status <= 599 and status != 200:
            details = ", ".join(f"{name}={value}" for name, value in error.items())
            issue = f"HTTP {status}" + (f" ({details})" if details else "")
            issue += ". Check project access and supported request settings"
        raise ValueError(f"{issue}. Reconcile results and charges before retrying.") from None
