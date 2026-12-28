"""Generate the MAKEDOC GUI prompts from the templates and JSON parameters.

    python generation_script.py                          all 9 prompts
    python generation_script.py --tier micro             one tier, all phases
    python generation_script.py --phase award-from-solicitation
                                                         one phase, all tiers

Reads docs/prompting/parameterized_prompts and docs/prompting/json_data, and
writes docs/prompting/generated_prompts. Paths are found relative to this file,
so it can be run from any directory.
"""
import argparse
import json
import re
import sys
from pathlib import Path

PROMPTING_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROMPTING_DIR / "json_data"
TEMPLATE_DIR = PROMPTING_DIR / "parameterized_prompts"
OUTPUT_DIR = PROMPTING_DIR / "generated_prompts"

TIERS = ("micro", "standard", "complex")

# Phase -> template file. The names mix hyphens and underscores, so they are
# listed here rather than built from the phase.
TEMPLATES = {
    "canonical-requisition": "generate-canonical-requisition.md",
    "solicitation-from-requisition": "generate-solicitation-from-requisition.md",
    "award-from-solicitation": "generate-award-from_solicitation.md",
}

# Line item key in the JSON -> placeholder prefix in the template
# (e.g. the second item's UnitPrice fills {{Price2}}).
LINE_ITEM_FIELDS = {
    "Description": "Description",
    "NAICS": "NAICS",
    "Unit": "Unit",
    "Qty": "Qty",
    "UnitPrice": "Price",
}

PLACEHOLDER = re.compile(r"\{\{(.*?)\}\}")


class PromptError(Exception):
    """A prompt cannot be generated from its template and parameters."""


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_template(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def placeholder_values(params):
    """Flatten the JSON parameters into {placeholder name: text}."""
    values = {key: str(value) for key, value in params.items() if key != "lineItems"}
    for idx, item in enumerate(params.get("lineItems", []), start=1):
        for key, prefix in LINE_ITEM_FIELDS.items():
            if key in item:
                values[f"{prefix}{idx}"] = str(item[key])
    return values


def substitute(template, params):
    """Fill every {{...}} in the template; fail if any has no value."""
    values = placeholder_values(params)
    names = dict.fromkeys(PLACEHOLDER.findall(template))
    missing = [name for name in names if not values.get(name, "").strip()]
    if missing:
        listed = ", ".join("{{" + name + "}}" for name in missing)
        raise PromptError(f"missing or blank value for {listed}")

    output = PLACEHOLDER.sub(lambda match: values[match.group(1)], template)
    if "{{" in output:
        line = output[: output.index("{{")].count("\n") + 1
        raise PromptError(f"unfilled '{{{{' remains on line {line}")
    return output


def render(tier, phase):
    """Return the finished prompt text for one tier and phase."""
    data_file = DATA_DIR / f"{tier}-generate-{phase}-parms.json"
    template_file = TEMPLATE_DIR / TEMPLATES[phase]
    try:
        return substitute(load_template(template_file), load_json(data_file))
    except (PromptError, json.JSONDecodeError) as err:
        raise PromptError(f"{data_file.name} + {template_file.name}: {err}") from err


def output_path(tier, phase):
    return OUTPUT_DIR / f"{tier}-generate-{phase}.md"


def write_output(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate the MAKEDOC GUI prompts.")
    parser.add_argument("--tier", choices=TIERS, help="only this tier (default: all)")
    parser.add_argument("--phase", choices=TEMPLATES, help="only this phase (default: all)")
    args = parser.parse_args(argv)

    tiers = [args.tier] if args.tier else TIERS
    phases = [args.phase] if args.phase else TEMPLATES

    # Render everything first, so an error leaves the existing prompts untouched.
    try:
        prompts = {
            output_path(tier, phase): render(tier, phase)
            for phase in phases
            for tier in tiers
        }
    except (PromptError, OSError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    for path, content in prompts.items():
        write_output(path, content)
        print(f"Generated: {path.relative_to(PROMPTING_DIR)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
