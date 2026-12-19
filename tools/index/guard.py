"""One place that decides who may write content-index.json.

18 Dec 2026. content-index.json is going to be GENERATED at publish time from the packs/index
shards, because the shards are the source of truth and the index is a claim about them. Four tools
still wrote the index directly, and a generator plus a writer on the same file is the one outcome
nobody wants: the last one to run wins and the result is a state no one designed.

So every direct write now goes through here. It refuses unless MYE_INDEX_WRITE=1 is set in the
environment, which only the publish path sets - inline, on the two commands that write the index
during a publish (the merge that measures partpdfs, and the generator itself). The refusal is loud
and names the alternative, because a tool that silently stops working is worse than one that says
why.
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
# 19 Dec 2026: THE GENERATOR LANDED. tools/index/gen_content_index.py runs in publish.sh's merge
# stage on every publish and is the only writer of content-index.json's subjects and lesson rows.
# The stage-wide export of MYE_INDEX_WRITE around that stage is gone.
#
# One allowance remains, and it is scoped to a single command rather than to a stage:
# merge_lessons.py writes content-index partpdfs, the page count of a merged document, which no
# shard carries and which the generator carries forward instead of re-deriving (re-deriving means
# opening ~2010 merged documents). publish.sh therefore sets the flag inline on the merge-only
# call and nowhere else. A tool that is not that call needing this flag is a new decision, not an
# extension of this one - and a flag that covers a whole stage is how a writer and a generator end
# up fighting where nobody can see it.
# ---------------------------------------------------------------------------------------------
