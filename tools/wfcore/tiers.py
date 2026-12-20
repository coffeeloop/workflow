"""Capability tiers and the tier -> model map (decision 0009 D1). Stdlib only."""
import re
from pathlib import Path

from wfcore.yamlish import parse_yaml

TIERS = ("deep", "standard", "fast")
EFFORTS = ("low", "medium", "high")
# Vendor model names never appear in prompts/: they live in .workflow/models.yaml.
VENDOR = re.compile(r"\b(opus|sonnet|haiku|fable|gemini|llama|mistral|gpt-?\d\S*|claude-(?:opus|sonnet|haiku|fable)\S*)",
                    re.IGNORECASE)


def load_models(*roots):
    """Merge `<root>/.workflow/models.yaml` files, later roots winning per host and tier. -> {host: {tier: model}}.
    Raises ValueError (message = REASON text) on a malformed file or an unknown tier."""
    out = {}
    for root in roots:
        f = Path(root) / ".workflow" / "models.yaml"
        if not f.is_file():
            continue
        data = parse_yaml(f.read_text()) or {}
        if not isinstance(data, dict):
            raise ValueError(f"{f}: must map host to tiers")  # noqa: TRY004 (REASON text, not a type bug)
        for host, tiers in data.items():
            if tiers is None:
                continue
            if not isinstance(tiers, dict):
                raise ValueError(f"{f}: {host} must map tier to model")  # noqa: TRY004
            for tier, model in tiers.items():
                if tier not in TIERS:
                    raise ValueError(f"{f}: unknown tier {tier} under {host} (use {', '.join(TIERS)})")
                if model:
                    out.setdefault(host, {})[tier] = str(model)
    return out


def model_for(models, host, tier):
    """The model a tier maps to on a host, or None (the host's default model)."""
    return (models.get(host) or {}).get(tier)
