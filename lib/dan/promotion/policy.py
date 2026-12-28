from dan.model.wuji import ACTOR, PUBLISH_EVIDENCE


def policy(integration_branch: str, base_branch: str) -> dict:
    publish = "|".join(PUBLISH_EVIDENCE)
    return {
        "transitions": {
            "land": {
                "default": ["approval"],
                "parents": {integration_branch: ["approval"]},
            },
            "publish": {
                "default": [publish],
                "parents": {base_branch: [publish]},
            },
        },
        "reporters": {"approval": ["kong", ACTOR]},
    }
