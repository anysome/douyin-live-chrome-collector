from __future__ import annotations

DEFAULT_LANE_PROFILE = "lean-team"
DEFAULT_PRESET = "lean-team"


def lane_profile_defaults(profile: str, slug: str) -> dict[str, str]:
    runtime_evidence_root = "./evidence/"
    if profile == "lean-team":
        return {
            "LANE_PROFILE": "lean-team",
        }
    return {
        "LANE_PROFILE": profile,
    }


def extract_lane_policy_defaults(defaults: dict[str, str | bool]) -> dict[str, str]:
    return {}
