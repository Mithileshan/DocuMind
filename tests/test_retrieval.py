from documind.chunking import Chunk
from documind.index import Hit
from documind.retrieval import bm25, fuse, rerank, retrieve, terms


POLICY = Chunk("leave", "a", "leave.txt", 0, "Full-time employees receive 22 days of vacation per year.")
ERROR = Chunk("vpn", "b", "vpn.txt", 0, "VPN-042 indicates the device certificate expired.")
RELATED = Chunk("other", "c", "other.txt", 0, "The VPN requires a security token for remote access.")


class FixtureIndex:
    def search(self, _question, _count):
        return [Hit(RELATED, 0.40, 1), Hit(ERROR, 0.35, 2), Hit(POLICY, 0.10, 3)]

    def all_chunks(self):
        return [POLICY, ERROR, RELATED]


def test_bm25_exact_identifier_outranks_generic_overlap():
    assert "vpn-042" in terms("VPN-042")
    hits = bm25("What does VPN-042 indicate?", FixtureIndex().all_chunks(), 5)
    assert hits[0].chunk == ERROR
    assert bm25("nebula", [ERROR], 5) == []


def test_fusion_deduplicates_and_rewards_agreement():
    first = [Hit(RELATED, 0.40, 1), Hit(ERROR, 0.35, 2)]
    second = [Hit(ERROR, 4.0, 1)]
    hits = fuse([first, second], 5)
    assert [hit.chunk for hit in hits] == [ERROR, RELATED]
    assert [hit.rank for hit in hits] == [1, 2]


def test_reranker_can_change_dense_candidate_order():
    fused = [Hit(RELATED, 0.03, 1), Hit(ERROR, 0.02, 2)]
    result = rerank("VPN-042 certificate expired", fused, {"vpn": 0.4, "other": 0.6}, 2)
    assert [hit.chunk for hit in result] == [ERROR, RELATED]


def test_retrieve_filters_unsupported_queries_before_generation():
    index = FixtureIndex()
    assert retrieve(index, "Where is the nearest supernova?", 5) == []
    assert retrieve(index, "Where is the nearest supernova?", 5, require_evidence=False)
    assert retrieve(index, "VPN-042 certificate expired", 5)[0].chunk == ERROR
    assert retrieve(index, "vacation days", 1, mode="bm25")[0].chunk == POLICY
