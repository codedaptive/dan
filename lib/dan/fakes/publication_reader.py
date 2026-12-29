from dan.ports.publication_reader import PublicationReader


class FakePublicationReader(PublicationReader):
    def __init__(self, observations: dict):
        self.observations = dict(observations)

    def observe(self, zone: str, request: str):
        return self.observations.get((zone, request))
