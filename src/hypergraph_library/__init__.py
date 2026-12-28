# Keeps what is joined with what: relations and groups of things, in readable files beside the things themselves.
# It knows no editor and needs no other package. See README.md.

from hypergraph_library.easy import Hypergraph, Relation
from hypergraph_library.library import Library, Watch
from hypergraph_library.model import Address, Damaged, Edge, Kind, NotPossible, Statement, Thing

__all__ = ["Address", "Damaged", "Edge", "Hypergraph", "Kind", "Library", "NotPossible", "Relation", "Statement", "Thing", "Watch"]
