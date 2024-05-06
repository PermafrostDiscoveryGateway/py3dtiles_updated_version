from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any

import numpy as np
import numpy.typing as npt

from py3dtiles.tileset import BoundingVolume
from py3dtiles.typing import BoundingVolumeSphereDictType

from ..exceptions import TilerException

if TYPE_CHECKING:
    from typing_extensions import Self

    from .bounding_volume_box import BoundingVolumeBox
    from .tile import Tile


class BoundingVolumeSphere(BoundingVolume[BoundingVolumeSphereDictType]):
    """
    Abstract class used as interface for box, region and sphere
    """

    def __init__(self) -> None:
        super().__init__()
        self._sphere: npt.NDArray[np.float64] | None = None

    @classmethod
    def from_dict(cls, bounding_volume_dict: BoundingVolumeSphereDictType) -> Self:
        bounding_volume_sphere = cls.from_list(bounding_volume_dict["sphere"])
        bounding_volume_sphere.set_properties_from_dict(bounding_volume_dict)

        return bounding_volume_sphere

    @classmethod
    def from_list(cls, sphere_list: npt.ArrayLike) -> Self:
        sphere = np.array(sphere_list, dtype=np.float64)

        valid, reason = BoundingVolumeSphere.is_valid(sphere)
        if not valid:
            raise ValueError(reason)

        bounding_volume_sphere = cls()
        bounding_volume_sphere._sphere = sphere
        return bounding_volume_sphere

    def is_box(self) -> bool:
        return False

    def is_region(self) -> bool:
        return False

    def is_sphere(self) -> bool:
        return True

    def get_center(self) -> npt.NDArray[np.float64]:
        if self._sphere is None:
            raise AttributeError("Bounding Volume Sphere is not defined.")

        return self._sphere[:3]

    def translate(self, offset: npt.NDArray[np.float64]) -> None:
        if self._sphere is None:
            raise AttributeError("Bounding Volume Sphere is not defined.")

        self._sphere[:3] += offset[:3]

    def transform(self, transform: npt.NDArray[np.float64]) -> None:
        """
        Apply the provided affine transformation matrix (4x4) to the box with :
        A = [
            [xx, xy, xz, xt],
            [yx, yy, yz, yt],
            [zx, zy, zz, zt],
            [0,  0,  0,  1 ],
        ]
        The xx, xy, ... is the rotation part and xt, yt and zt, the translation part
        See https://en.wikipedia.org/wiki/Transformation_matrix#Affine_transformations

        Since bounding volume sphere has only one scale factor: radius,
        the max scaling factor is applied to the radius.

        :param transform: transformation matrix (4x4) to be applied
        """
        if self._sphere is None:
            raise AttributeError("Bounding Volume Sphere is not defined.")

        # Ensure the transformation matrix is not flatten
        transform = transform.reshape((4, 4))

        # Search the largest scaling factor
        scaling = np.abs(transform.diagonal())[:3]
        max_scaling_factor = max(scaling)
        # and apply it to the radius of the sphere
        self._sphere[-1] *= max_scaling_factor

        # then translate
        offset = transform[3, :3]
        self.translate(offset)

    def add(self, other: BoundingVolume[Any]) -> None:
        if other.is_sphere():
            other_sphere: BoundingVolumeSphere = other  # type: ignore[assignment]

            if other_sphere._sphere is None:
                return

            if self._sphere is None:
                # Then it is safe to overwrite
                self._sphere = copy.deepcopy(other_sphere._sphere)
                return

            center1, center2 = self._sphere[:3], other_sphere._sphere[:3]
            radius1, radius2 = self._sphere[-1], other_sphere._sphere[-1]
            vector = (center1 - center2) / np.linalg.norm(center1 - center2)
            opposite1 = center1 + vector * radius1
            opposite2 = center2 - vector * radius2

        elif other.is_box():
            other_box: BoundingVolumeBox = other  # type: ignore[assignment]

            if other_box._box is None:
                return

            if self._sphere is None:
                # Then define an empty sphere inside the box
                self._sphere = np.array((*other_box.get_center(), 0))

            sphere_center = self._sphere[:3]
            sphere_radius = self._sphere[-1]

            # box diagonal
            box_corners = other_box.get_corners()
            box_diagonal_distance = np.linalg.norm(box_corners[0] - box_corners[-1])

            # max box corner to sphere border distance
            distances = np.sqrt(np.sum((box_corners - sphere_center) ** 2, axis=1))
            box_corner_sphere_border_distance = np.max(distances) + sphere_radius

            # the case where sphere is included in box
            if box_diagonal_distance > box_corner_sphere_border_distance:
                opposite1 = box_corners[0]
                opposite2 = box_corners[-1]
            else:
                biggest_distance_idx = np.argmax(distances)

                opposite1 = box_corners[biggest_distance_idx]
                vector = (opposite1 - sphere_center) / np.linalg.norm(
                    opposite1 - sphere_center
                )
                opposite2 = sphere_center - vector * sphere_radius

        else:  # region
            raise NotImplementedError(
                "The add method doesn't work with BoundingVolumeRegion"
            )

        new_center = (opposite1 + opposite2) / 2
        new_radius = np.linalg.norm(opposite1 - opposite2) / 2
        self._sphere[:3] = new_center
        self._sphere[-1] = new_radius

    def sync_with_children(self, owner: Tile) -> None:
        # We reset to some dummy state of this Bounding Volume Box so we
        # can add up in place the boxes of the owner's children
        # If there is no child, no modifications are done.
        for child in owner.children:
            if child.bounding_volume is None:
                raise TilerException("Child should have a bounding volume.")

            bounding_volume = copy.deepcopy(child.bounding_volume)
            bounding_volume.transform(child.transform)
            if not bounding_volume.is_box() or bounding_volume.is_sphere():
                raise TilerException(
                    "All children must also have a box as bounding volume "
                    "if the parent has a bounding box/sphere"
                )
            self.add(bounding_volume)

    def get_corners(self) -> list[npt.NDArray[np.float64]]:
        if self._sphere is None:
            raise AttributeError("Bounding Volume Sphere is not defined.")

        center = self._sphere[:3]
        radius = self._sphere[-1]
        mul_matrix = np.array(
            (
                (1, 0, 0),
                (-1, 0, 0),
                (0, 1, 0),
                (0, -1, 0),
                (0, 0, 1),
                (0, 0, -1),
            )
        )

        return list((mul_matrix * radius) + center)

    def to_dict(self) -> BoundingVolumeSphereDictType:
        if self._sphere is None:
            raise AttributeError("Bounding Volume Sphere is not defined.")

        dict_data: BoundingVolumeSphereDictType = {"sphere": list(self._sphere)}
        return self.add_root_properties_to_dict(dict_data)

    @staticmethod
    def is_valid(sphere: npt.NDArray[np.float64]) -> tuple[bool, str]:
        if sphere is None:
            return False, "Bounding Volume Sphere is not defined."
        if sphere.ndim != 1:
            return False, "Bounding Volume Sphere has wrong dimensions."
        if sphere.shape[0] != 4:
            return False, "Warning: Bounding Volume Sphere must have 6 elements."
        return True, ""
