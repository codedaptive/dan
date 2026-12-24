from dan.paths.new_stored_names import NEW_STORED

TOOL_IDENTITY = {
    "GIT_AUTHOR_NAME": NEW_STORED.made_by,
    "GIT_COMMITTER_NAME": NEW_STORED.made_by,
    "GIT_AUTHOR_EMAIL": f"{NEW_STORED.author}@local",
    "GIT_COMMITTER_EMAIL": f"{NEW_STORED.author}@local",
}
