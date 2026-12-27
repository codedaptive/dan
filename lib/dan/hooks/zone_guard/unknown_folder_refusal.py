def unknown_folder_refusal(how: str, path: str) -> str:
    return (f"{how} `{path}`: a relative path in a folder the guard cannot know (after a cd it cannot read, or under "
            "sudo -i or sudo -R); write the path out, or make the change with the Edit tool")
