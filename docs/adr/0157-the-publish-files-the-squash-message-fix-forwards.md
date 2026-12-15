# 0157: the publish files the squash message's fix-forwards

- **Status:** accepted. Live through creator's hotfix publish-files-fixforwards (`4c532f3af`, cherry-picked from
  zone/land `9b5b76e07` and `104b3a530`). Land's squash carries the same code.
- **Date:** 2026-12-14
- **Who decided:** creator, as a hotfix (SPEC v5.5 §22), on land's change (land #34713, Orc-Dan #34754). Runtime
  raised the spec gap (#34768), and Orc-Dan relayed it (#34770). The designer folds it into the spec here.

## What changed in the spec
- **SPEC v5.5 §7 step 3, "Review by fix-forward":** Kong files only his own code findings. Each `FIX-FORWARD:` line the
  lead returned in the squash message is filed by the publish of that squash, on every v5.5 team:
  - as a finding on the published change, by `squash-fix-forward`;
  - once, under the findings lock, and never twice for the same line, or for the same file and description;
  - with its owner, severity and kind read from the line's head:
    - the owner is the zone named in brackets, or else the zone that owns the file;
    - the severity is `sev N`, or else 3;
    - the kind is a finding kind the head names, or else `other`;
  - and routed like any other finding.
- A line the publish cannot file waits in `<team>/squash-fix-forwards.json`, and each later publish tries it again.
- **SPEC v5.5 §21 step 3:** the post-publish reviews do not file those lines again.

## Why
- Filing them depended on Kong turning each line into a finding by hand after the publish. That cost a model turn for
  every line, and any line he did not file never reached the zone.
- The squash message already carries everything the finding needs. The publish is the one step that runs exactly once
  for each published squash.
