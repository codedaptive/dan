from dan.model.herdr_app_error import HerdrAppError


def herdr_app_unknown(error: HerdrAppError) -> bool:
    return any(wording in str(error) for wording in ('no space "', 'no tab "'))
