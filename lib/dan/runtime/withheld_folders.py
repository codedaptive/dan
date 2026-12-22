def withheld_folders(folders: list[str], approved: list[str]) -> list[str]:
    return [folder for folder in folders if folder not in approved]
