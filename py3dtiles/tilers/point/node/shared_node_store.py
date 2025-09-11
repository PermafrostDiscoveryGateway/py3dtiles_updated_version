import gc
import time
from dataclasses import dataclass
from pathlib import Path
from sys import getsizeof
from typing import Optional

import lz4.frame as gzip

from py3dtiles.exceptions import TilerException
from py3dtiles.utils import node_name_to_path

BYTES_TO_MB = 1.0 / 1024**2


@dataclass
class NodeMetadata:
    """Class for keeping track of an item in inventory.

    :param timer: clock time at which the entry has been created
    :param data_idx: index at which the entry has been stored in the cache structure
    """

    timer: float
    data_idx: int

    def memory_size(self) -> int:
        """Total memory size of the entry metadata, that should be considered into the total cache
        size computation.

        :return: Number of bytes for the class attributes plus the class itself as a container.

        """
        return getsizeof(self) + getsizeof(self.timer) + getsizeof(self.data_idx)


class SharedNodeStore:
    """A class that implements a compressed storage for arbitrary data, that is able to limit the
    amount of RAM it uses by temporary storing part of the storage on disk for later retrieval.

    The memory limit is not automatic at the moment, but instead is done by calling
    `self.control_memory_usage`.

    :param folder: where to write the node data when the cache is emptied

    """

    def __init__(self, folder: Path) -> None:
        """Construct a SharedNodeStore.

        :param folder: where to store the piece of data that go over the limit

        """
        self.metadata: dict[bytes, Optional[NodeMetadata]] = {}
        self.data: list[Optional[bytes]] = []
        self.folder = folder
        self.stats = {
            "hit": 0,
            "miss": 0,
            "new": 0,
        }
        self.reset_memory_size()

    @property
    def cache_size(self) -> float:
        """An estimate of the amount of memory occupied by the node store (in MB)."""
        return BYTES_TO_MB * (self.content_memory_size + self.container_memory_size)

    def reset_memory_size(self) -> None:
        """Reset the memory size metrics (done at initialization or when the cache is emptied)"""
        self.content_memory_size = 0
        self.container_memory_size = getsizeof(self.data) + getsizeof(self.metadata)

    def control_memory_usage(self, max_size_mb: int, verbose: int) -> None:
        """Limit the memory usage of this instance.

        The cache size is arbitrarily lower-bounded to 200MB for convenience. This limit is an old
        legacy, which could be questioned.

        :param max_size_mb: Maximal cache size (in megabytes). If the provided value is smaller than 200MB, the parameter has no effect.

        :param verbose: level of verbosity (print debug string if larger than 2, print some cache statistics if larger than 3)

        """
        max_size_mb = max(max_size_mb, 200)

        if verbose >= 3:
            self.print_statistics()

        if self.cache_size < max_size_mb:
            return

        if verbose >= 2:
            print(
                f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>> CACHE CLEANING [{self.cache_size}MB / {max_size_mb}MB]"
            )
        self.remove_oldest_nodes()
        gc.collect()

        if verbose >= 2:
            print("<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<< CACHE CLEANING")

    def get(self, name: bytes, stat_inc: int = 1) -> bytes:
        """Get a node storage. The node is either in cache (hit) or on the disk (miss) or does not
        exist (new).

        :param name: the name of the node
        :param stat_inc: statistics increment step
        :return: the binary node data

        """
        metadata = self.metadata.get(name)
        data = b""
        if metadata is not None:
            tmp_data = self.data[metadata.data_idx]
            if tmp_data is None:
                raise TilerException(
                    "tmp_data shouldn't be None if metadata is not None."
                )
            else:
                data = tmp_data
            self.stats["hit"] += stat_inc
        else:
            node_path = node_name_to_path(self.folder, name)
            if node_path.exists():
                self.stats["miss"] += stat_inc
                with node_path.open("rb") as f:
                    data = f.read()
            else:
                self.stats["new"] += stat_inc
            # should we cache this node?

        return data

    def remove(self, name: bytes) -> None:
        """Remove a node from this storage. The data are also removed from the store folder on the
        disk, if relevant.

        :param name: the name of the node

        """
        meta = self.metadata.pop(name, None)

        node_path = node_name_to_path(self.folder, name)
        if meta is None:
            if not node_path.exists():
                raise FileNotFoundError(f"{node_path} should exist")
        else:
            self.content_memory_size -= getsizeof(meta)
            content = self.data[meta.data_idx]
            if content is None:
                raise TilerException(
                    f"{name!r} is present in self.metadata but not in self.data."
                )
            self.content_memory_size -= len(content)
            self.container_memory_size = getsizeof(self.data) + getsizeof(self.metadata)
            self.data[meta.data_idx] = None

        if node_path.exists():
            node_path.unlink()

    def put(self, name: bytes, data: bytes) -> None:
        """Insert or change the data associated to the node.

        :param name: the name of the node
        :param data: data that should be inserted into the store

        """
        compressed_data = gzip.compress(data)

        metadata = self.metadata.get(name)
        if metadata is None:
            metadata = NodeMetadata(time.time(), len(self.data))
            self.data.append(compressed_data)
        else:
            metadata = NodeMetadata(time.time(), metadata.data_idx)
            self.data[metadata.data_idx] = compressed_data
        self.metadata.update([(name, metadata)])

        self.content_memory_size += len(compressed_data) + getsizeof((name, metadata))
        self.container_memory_size = getsizeof(self.data) + getsizeof(self.metadata)

    def remove_oldest_nodes(self) -> None:
        """Delete the cache entries and write them onto the file system, by using the store folder."""
        for node_name, node_metadata in self.metadata.items():
            if node_metadata is None:
                continue
            data = self.data[node_metadata.data_idx]
            if data is None:
                raise TilerException(
                    f"{node_name!r} is present in self.metadata but not in self.data."
                )
            node_path = node_name_to_path(self.folder, node_name)
            with node_path.open("wb") as fobj:
                fobj.write(data)

        self.metadata = {}
        self.data = []
        self.reset_memory_size()

    def print_statistics(self) -> None:
        """Print some cache statistics (how many data entries are hit, missed or new)."""
        print(
            "Stats: Hits = {}, Miss = {}, New = {}".format(
                self.stats["hit"], self.stats["miss"], self.stats["new"]
            )
        )
