"""One place that decides who may write content-index.json.

18 Dec 2026. content-index.json is going to be GENERATED at publish time from the packs/index
shards, because the shards are the source of truth and the index is a claim about them. Four tools
still wrote the index directly, and a generator plus a writer on the same file is the one outcome
nobody wants: the last one to run wins and the result is a state no one designed.

So every direct write now goes through here. It refuses unless MYE_INDEX_WRITE=1 is set in the
environment, which only the publish path sets while the generator is not yet in place. The refusal
is loud and names the alternative, because a tool that silently stops working is worse than one that
says why.
"""
import os, sys

MSG = ("REFUSED: %s tried to write %s directly. content-index.json is generated at publish time "
       "from the packs/index shards; a tool that writes it fights the generator. Set "
       "MYE_INDEX_WRITE=1 only from the publish path, or write the shard instead.")


def require_index_write(tool, path):
    if os.environ.get("MYE_INDEX_WRITE") == "1":
        return True
    sys.stderr.write(MSG % (tool, path) + "\n")
    raise SystemExit(3)

# ---------------------------------------------------------------------------------------------
# EXPIRES WHEN THE GENERATOR LANDS. One allowance is outstanding and it is deliberate:
#   tools/deploy/publish.sh exports MYE_INDEX_WRITE=1 around the merge stage, because
#   merge_lessons.py still maintains content-index.json and there is no generator yet to do it.
#   That is the ONLY place the flag is set. The moment a generator writes the index at publish
#   time, that line in publish.sh must be DELETED, not left in place - a writer plus a generator
#   with a flag in front of it is the same fight as a writer plus a generator, only harder to see.
# Who removes it: whoever lands the generator, in the same change, and they report it to main
# rather than assuming it happened. This note and the note in publish.sh are the two reminders.
# ---------------------------------------------------------------------------------------------
