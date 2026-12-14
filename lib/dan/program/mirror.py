"""The detached mirror job. Its positional arguments are the ordered refspecs."""
# The mirror's one background job: the push (when there are branches), then v1's branch sweep (when CT_MANIFEST is
# set), whatever the push answered. $0 is a label; the refspecs are the arguments; CT_REPO, CT_REMOTE, CT_V1 and
# CT_MANIFEST come in the environment. A branch gone since the list was made (a landing deleted it) is dropped
# first: one missing source refspec fails the whole push (moot, 2026-11-14 06:04: docs-stamp-5218f2eb2d, and none of
# 98 went). When the push of two or more branches fails, each is pushed on its own, so a branch the repo's pre-push
# hook refuses holds back only itself (moot, 2026-11-16 09:05-13:05: the hook refused one branch, and five hourly
# pushes of about 99 went nowhere). Each refused one is named in backup.log.
PUSH_THEN_SWEEP = ('n=$#; while [ "$n" -gt 0 ]; do r=$1; shift; n=$((n - 1)); '
                   'if git -C "$CT_REPO" rev-parse -q --verify "${r%%:*}" >/dev/null; then set -- "$@" "$r"; fi; '
                   'done; '
                   'if [ "$#" -gt 0 ] && ! git -C "$CT_REPO" push --force "$CT_REMOTE" "$@" && [ "$#" -gt 1 ]; then '
                   'echo "backup: the push of $# branches failed; pushing each on its own"; '
                   'for r in "$@"; do git -C "$CT_REPO" push --force "$CT_REMOTE" "$r" '
                   '|| echo "backup: not pushed: ${r%%:*}"; done; fi; '
                   'if [ -n "$CT_MANIFEST" ]; then exec "$CT_V1" sweep-branches "$CT_MANIFEST"; fi')
