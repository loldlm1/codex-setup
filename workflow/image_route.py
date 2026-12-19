#!/usr/bin/env python3
"""Choose an image route from qualified observations. Never calls a provider."""

import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import sys


ROUTES = ("native", "api", "deterministic")


def strings(values):
    if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
        raise ValueError("Expected a list of strings.")
    return values


def money(value):
    if not isinstance(value, str):
        raise ValueError("Record USD amounts as decimal strings.")
    amount = Decimal(value)
    if not amount.is_finite() or amount < 0:
        raise ValueError("Expected a finite nonnegative USD amount.")
    return amount


def total(value):
    return Decimal("Infinity") if value == "unlimited" else money(value)


def authorized(brief, preferences):
    allowed = preferences.get("IMAGE_BILLING_SCOPE")
    mode = preferences.get("IMAGE_SPENDING_AUTHORIZATION", "manual")
    if allowed not in ("task", "story", "both") or mode not in ("manual", "persistent"):
        return False
    if "billing_scope" in brief:
        scope = brief["billing_scope"]
        if scope not in ("task", "story") or allowed not in (scope, "both"):
            return False
    if "api_authorized" in brief:
        return brief["api_authorized"] is True
    return mode == "persistent" and (allowed == "both" or "billing_scope" in brief)


def matching_preview(brief, capability):
    preview = capability.get("preview", {})
    settings = preview.get("settings", {})
    return (preview.get("operation") in ("generate", "edit")
            and preview["operation"] == brief.get("operation")
            and settings.get("output_format") == brief["format"]
            and capability.get("model") and settings.get("model") == capability["model"])


def choose(brief, preferences):
    """Apply task constraints, available capabilities and the private host preferences."""
    order = preferences.get("IMAGE_ORDER", "automatic")
    priority = preferences.get("IMAGE_PRIORITY", "balanced")
    integrations = preferences.get("IMAGE_INTEGRATIONS", "native,api").split(",")
    explicit = brief.get("explicit_route")
    observations = brief["routes"]
    approved = strings(brief["approved_routes"])
    if (not isinstance(brief["format"], str) or not brief["format"]
            or not set(approved).issubset(ROUTES) or not isinstance(observations, dict)):
        raise ValueError("Invalid image brief.")
    if priority not in ("balanced", "quality", "latency") or not set(integrations).issubset(("native", "api")):
        raise ValueError("Invalid host image preferences.")
    if order not in ("automatic", "native-first", "api-first") or explicit not in (*ROUTES, None):
        raise ValueError("Invalid image route preference or explicit route.")
    if brief["kind"] not in ("creative", "precise"):
        raise ValueError("Classify the brief as creative or precise.")

    rejected = {}
    for route in ROUTES:
        capability = observations.get(route, {})
        formats = strings(capability.get("formats", []))
        if route not in approved or (explicit and explicit != route):
            rejected[route] = "route not approved for this brief"
        elif route in ("native", "api") and route not in integrations:
            rejected[route] = "integration excluded by host settings"
        elif capability.get("available") is not True:
            rejected[route] = "operational availability unverified or unavailable"
        elif brief["format"] not in formats:
            rejected[route] = "required format unsupported by actual client"
        elif capability.get("suitable") is not True:
            rejected[route] = "suitability unverified or insufficient"
        elif route == "api":
            client = capability.get("client", "helper")
            if client not in ("direct", "helper"):
                rejected[route] = "unknown API client"
            elif client == "direct" and not matching_preview(brief, capability):
                rejected[route] = "direct preview missing or mismatched"
            elif client == "direct" and capability.get("project_access") is not True:
                rejected[route] = "direct project access unverified"
            elif capability.get("key_configured") is not True:
                rejected[route] = "image key missing or unchecked"
            elif not authorized(brief, preferences):
                rejected[route] = "paid request not authorized"
            else:
                ceiling = total(preferences.get("IMAGE_BUDGET_USD", "0"))
                remaining = total(brief.get("remaining_budget_usd", "0"))
                cost = capability.get("estimated_cost_usd")
                if cost is None:
                    rejected[route] = "request cost unverified"
                elif not (0 < money(cost) <= remaining <= ceiling):
                    rejected[route] = "insufficient or unreconciled budget"

    material_benefit = priority in strings(observations.get("api", {}).get("verified_advantage", []))
    prefer_api = order == "api-first" or (order == "automatic" and material_benefit)
    candidates = ["api", "native"] if prefer_api else ["native", "api"]
    if brief["kind"] == "precise":
        candidates.insert(0, "deterministic")
    else:
        candidates.append("deterministic")
    selected = next((route for route in candidates if route not in rejected), None)
    capability = observations.get(selected, {})
    preferred = explicit or candidates[0]
    client = capability.get("client") if selected == "api" else None
    return {
        "route": selected,
        "client": client,
        "settings": capability["preview"]["settings"] if client == "direct" else None,
        "model": capability.get("model"),
        "estimated_cost_usd": capability.get("estimated_cost_usd"),
        "preferred_route": preferred,
        "alternative": selected is not None and selected != preferred,
        "rejected": rejected,
        "status": "selected for review" if selected else "pending",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path, help="JSON brief with nonsecret, qualified observations")
    parser.add_argument("--preferences-stdin", action="store_true", help="validated --image-preferences output")
    args = parser.parse_args()
    try:
        brief = json.loads(args.brief.read_text())
        preferences = dict(line.rstrip("\n").split("=", 1) for line in sys.stdin if line.strip()) if args.preferences_stdin else {}
        decision = choose(brief, preferences)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, InvalidOperation):
        parser.error("Check the brief and validated preference inputs locally.")
    print(json.dumps(decision, indent=2))
    return 0 if decision["route"] else 1


if __name__ == "__main__":
    sys.exit(main())
