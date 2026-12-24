def native_errors(errors, job, ports, *args, **kwargs):
    """Expose original OS errors at the command boundary when an adapter retained the cause."""
    try:
        return job(ports, *args, **kwargs)
    except errors as error:
        if error.__cause__ is not None:
            raise error.__cause__ from None
        raise
