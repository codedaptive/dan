def config_items(path):
    from configparser import RawConfigParser
    parser = RawConfigParser(strict=False)
    parser.read(path)
    return [(section.replace(' "', '.').rstrip('"') + "." + key, value)
            for section in parser.sections() for key, value in parser.items(section)]
