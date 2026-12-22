from dan.buildq.runner.is_lane_job import is_lane_job


def lane_order(jobs: list[dict]) -> list[dict]:
    return sorted((j for j in jobs if j.get("state") == "queued" and is_lane_job(j)),
                  key=lambda j: (not j.get("front"), j["submitted"]))
