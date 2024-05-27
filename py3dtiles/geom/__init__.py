import dataclasses
import numpy.typing as npt
import numpy as np
from typing_extensions import Self
from typing import List, Union, Optional
from collections.abc import Sequence

MIN_AABB_SIZE = 0.00001


@dataclasses.dataclass
class Vec3:
    x: float
    y: float
    z: float

    @classmethod
    def from_array(cls, array: Union[npt.NDArray[np.float64], Sequence[float]]) -> Self:
        return cls(x=array[0], y=array[1], z=array[2])

    def to_numpy_array(self) -> npt.NDArray[np.float64]:
        return np.array([self.x, self.y, self.z])

    def clone(self) -> Self:
        return dataclasses.replace(self)

    def add(self, o: Union[Self, List[float]]) -> Self:
        if isinstance(o, Vec3):
            self.x = self.x + o.x
            self.y = self.y + o.y
            self.z = self.z + o.z
        else:
            self.x = self.x + o[0]
            self.y = self.y + o[1]
            self.z = self.z + o[2]
        return self

    def add_scalar(self, scalar: float) -> Self:
        self.x = self.x + scalar
        self.y = self.y + scalar
        self.z = self.z + scalar
        return self

    def sub(self, o: Union[Self, List[float]]) -> Self:
        if isinstance(o, Vec3):
            self.x = self.x - o.x
            self.y = self.y - o.y
            self.z = self.z - o.z
        else:
            self.x = self.x - o[0]
            self.y = self.y - o[1]
            self.z = self.z - o[2]
        return self

    def negate(self) -> Self:
        self.x = -self.x
        self.y = -self.y
        self.z = -self.z
        return self

    def multiply(self, factor: Self) -> Self:
        self.x = self.x * factor.x
        self.y = self.y * factor.y
        self.z = self.z * factor.z
        return self

    def multiply_scalar(self, scalar: float) -> Self:
        self.x = self.x * scalar
        self.y = self.y * scalar
        self.z = self.z * scalar
        return self

    def divide(self, v: Self) -> Self:
        self.x = self.x / v.x
        self.y = self.y / v.y
        self.z = self.z / v.z
        return self

    def divide_scalar(self, scalar: float) -> Self:
        self.x = self.x / scalar
        self.y = self.y / scalar
        self.z = self.z / scalar
        return self

    def max(self, val: float) -> Self:
        self.x = max(self.x, val)
        self.y = max(self.y, val)
        self.z = max(self.z, val)
        return self


@dataclasses.dataclass
class Aabb:
    min: Vec3
    max: Vec3

    def extend(self, other: Self) -> None:
        """
        Extend this aabb inplace to include other

        :param other: another Aabb
        """
        self.min.x = min(self.min.x, other.min.x)
        self.min.y = min(self.min.y, other.min.y)
        self.min.z = min(self.min.z, other.min.z)
        self.max.x = max(self.max.x, other.max.x)
        self.max.y = max(self.max.y, other.max.y)
        self.max.z = max(self.max.z, other.max.z)

    def make_valid(self) -> None:
        """
        Modify inplace the aabb so that no dimension is 0-sized
        """
        if self.min.x == self.max.x:
            self.max.x = self.max.x + MIN_AABB_SIZE
        if self.min.y == self.max.y:
            self.max.y = self.max.y + MIN_AABB_SIZE
        if self.min.z == self.max.z:
            self.max.z = self.max.z + MIN_AABB_SIZE

    def get_center(self) -> Vec3:
        center = dataclasses.replace(self.max)
        center.sub(self.min)
        center.multiply_scalar(0.5)
        return center

    def get_size(self) -> Vec3:
        size = dataclasses.replace(self.max)
        size.sub(self.min)
        return size

    def apply_offset(self, offset: Vec3) -> None:
        self.min.sub(offset)
        self.max.sub(offset)

    def compute_spacing(self) -> float:
        return float(np.linalg.norm(self.max.to_numpy_array() - self.min.to_numpy_array()) / 125)

    def apply_scale(self, scale: Vec3) -> None:
        self.min.multiply(scale)
        self.max.multiply(scale)

    def is_point_inside(self, point: Vec3) -> bool:
        return self.min.x <= point.x < self.max.x and \
            self.min.y <= point.y < self.max.y and \
            self.min.z <= point.z < self.max.z


    @classmethod
    def from_array(cls, min: Union[npt.NDArray[np.float64], Sequence[float]], max: Union[npt.NDArray[np.float64], Sequence[float]]) -> Self:
        return cls(min=Vec3.from_array(min), max=Vec3.from_array(max))

@dataclasses.dataclass
class OffsetScale:
    offset: Vec3
    scale: Vec3
    rotation_matrix: Optional[npt.NDArray[np.float64]] = None
    mysterious_additional_param: Optional[float] = None
