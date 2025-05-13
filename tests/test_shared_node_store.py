from pathlib import Path

from py3dtiles.tilers.point.node import SharedNodeStore


def test_remove_oldest_nodes(tmp_dir: Path) -> None:
    shared_node_store = SharedNodeStore(tmp_dir)

    assert len(shared_node_store.data) == 0
    assert len(shared_node_store.metadata) == 0

    shared_node_store.put(b"0", b"11111111")

    assert len(shared_node_store.data) == 1
    assert len(shared_node_store.metadata) == 1

    shared_node_store.remove_oldest_nodes()

    assert len(shared_node_store.data) == 0
    assert len(shared_node_store.metadata) == 0
