import numpy as np

from py3dtiles.geom import Aabb, Vec3
from numpy.testing import assert_array_equal


class TestAabb:

    def test_extent(self) -> None:
        # TODO
        ...

    def test_make_valid(self) -> None:
        aabb = Aabb.from_array([0.0, 0.0, 0.0], [1.0, 1.0, 1.0])
        aabb.make_valid()
        np.testing.assert_array_equal(aabb.min.to_numpy_array(), [0, 0, 0])
        np.testing.assert_array_equal(aabb.max.to_numpy_array(), [1.0, 1.0, 1.0])
        aabb = Aabb.from_array([0, 0, 0], [0, 0, 0])
        aabb.make_valid()
        assert aabb == Aabb.from_array([0, 0, 0], [0.00001, 0.00001, 0.00001])
        aabb = Aabb.from_array([9, 10, 11], [9, 10, 11])
        aabb.make_valid()
        assert aabb == Aabb.from_array(
            [9, 10, 11], [9.00001, 10.00001, 11.00001]
            )
        aabb = Aabb.from_array([9, 12, 14], [10, 13, 15])
        aabb.make_valid()
        assert aabb == Aabb.from_array([9, 12, 14], [10, 13, 15])
        aabb = Aabb.from_array([9, 12, 14], [9, 13, 15])
        aabb.make_valid()
        assert aabb == Aabb.from_array([9, 12, 14], [9.00001, 13, 15])

# TODO
    def test_get_center(self) -> None:
        ...

    def test_get_size(self) -> None:
        ...

    def test_apply_offset(self) -> None:
        ...

    def test_compute_spacing(self) -> None:
        ...

    def test_apply_scale(self) -> None:
        ...

    def test_from_array(self) -> None:
        ...

class TestVec3:

    def test_from_array(self) -> None:
        assert Vec3.from_array([1, 2, 3]) == Vec3(x=1, y=2, z=3)

    def test_to_numpy_array(self) -> None:
        assert_array_equal(Vec3(x=1, y=2, z=3).to_numpy_array(), np.array([1, 2, 3]))

    def test_add(self) -> None:
        v1 = Vec3(x=1, y=2, z=3)
        v2 = Vec3(x=9, y=7, z=5)
        v1.add(v2)
        assert v1 == Vec3(x=10, y=9, z=8)

    def test_sub(self) -> None:
        v1 = Vec3(x=1, y=2, z=3)
        v2 = Vec3(x=9, y=7, z=5)
        v1.sub(v2)
        assert v1 == Vec3(x=-8, y=-5, z=-2)

    def test_multiply_scalar(self) -> None:
        v = Vec3(x=1, y=2, z=3)
        v.multiply_scalar(1.5)
        assert v == Vec3(x=1.5, y=3, z=4.5)

