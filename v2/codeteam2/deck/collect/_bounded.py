def _bounded(job, seconds, label, errors):
    try:
        return job.result(timeout=seconds)
    except TimeoutError:
        errors.append(f"{label}: no answer in {seconds} s")
        return None
