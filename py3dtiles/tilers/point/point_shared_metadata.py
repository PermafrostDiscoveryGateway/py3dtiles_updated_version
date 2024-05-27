from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from pyproj import Transformer

from py3dtiles.tilers.base_tiler import SharedMetadata
from py3dtiles.geom import Aabb, Vec3


@dataclass
class PointSharedMetadata(SharedMetadata):
    transformer: Optional[Transformer]
    root_aabb: Aabb
    root_spacing: float
    scale: Vec3
    out_folder: Path
    write_rgb: bool
    color_scale: Optional[float]
    write_classification: bool
    verbosity: int
