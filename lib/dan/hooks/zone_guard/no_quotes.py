from collections.abc import Mapping
from types import MappingProxyType


NO_QUOTES: Mapping[str, bool] = MappingProxyType({})
