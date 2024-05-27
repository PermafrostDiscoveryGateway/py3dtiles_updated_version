from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import numpy as np
import numpy.typing as npt
from pyproj import CRS, Transformer

from py3dtiles.geom import Aabb, OffsetScale, Vec3


# TODO document these classes
@dataclass
class PortionDescription:
    filename: Path
    portion: range
    # if the file format allows us to seek the starting position of this portion, we keep the byte offset
    byte_offset: Optional[int] = None


@dataclass
class PointReaderMetadata:
    portions: List[PortionDescription]
    aabb: Aabb
    crs_in: Optional[CRS]
    point_count: int
    avg_min: Vec3


@dataclass
class PointcloudPortion:
    coords: npt.NDArray[np.float32]
    colors: Optional[npt.NDArray[np.uint8]]
    classification: Optional[npt.NDArray[np.uint8]]


class Reader(ABC):
    @staticmethod
    @abstractmethod
    def get_metadata(path: Path, fraction: int = 100) -> PointReaderMetadata:
        """
        Returns the metadata about a pointcloud file

        TODO documentation
        """

    @staticmethod
    @abstractmethod
    def read(
        portion_desc: PortionDescription,
        offset_scale: OffsetScale,
        transformer: Optional[Transformer],
        color_scale: Optional[float],
    ) -> Iterator[PointcloudPortion]:
        """
        Read a portion of the pointcloud file

        TODO documentation
        """
