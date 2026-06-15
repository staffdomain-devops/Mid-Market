import json
import os
from datetime import date


def compute_timing_context(days_to_eofy: int) -> str:
    if days_to_eofy > 14:
        return "pre_eofy_full"
    elif days_to_eofy >= 1:
        return "pre_eofy_compressed"
    else:
        return "post_eofy"


def main():
    runner_temp = os.environ["RUNNER_TEMP"]
    out_path = os.path.join(runner_temp, "campaign_tokens.json")

    today = date.today()
    eofy_date = date(today.year if today.month < 7 else today.year + 1, 6, 30)
    days_to_eofy = (eofy_date - today).days

    output = {
        "current_date": today.isoformat(),
        "campaign_timing_context": compute_timing_context(days_to_eofy),
        "days_to_eofy": days_to_eofy,
    }

    with open(out_path, "w") as f:
        json.dump(output, f, indent=2)

    print(
        f"campaign_tokens.json written: "
        f"current_date={output['current_date']}, "
        f"timing={output['campaign_timing_context']}, "
        f"days_to_eofy={days_to_eofy}"
    )


if __name__ == "__main__":
    main()
