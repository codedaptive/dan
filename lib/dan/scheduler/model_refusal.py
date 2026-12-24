from dan.model.route import route


def model_refusal(harness: str, model: object, routing: dict | None) -> str | None:
    try:
        route(harness, model, routing=routing)
    except ValueError as error:
        return str(error)
    return None
