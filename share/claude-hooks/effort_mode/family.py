FAMILIES = ("opus", "sonnet", "haiku", "fable", "astra", "sol", "terra", "luna")

def family(model):
    m = (model or "").lower()
    return next((f for f in FAMILIES if f in m), "")
