import unittest
from typing import List

import numpy as np
from numpy.testing import assert_array_almost_equal, assert_array_equal

from py3dtiles.tileset import BoundingVolumeBox, BoundingVolumeSphere

DUMMY_MATRIX = [1, 1, 1, 2]


class TestBoundingVolumeSphere(unittest.TestCase):
    @classmethod
    def build_sphere_sample(cls) -> BoundingVolumeSphere:
        return BoundingVolumeSphere.from_list(DUMMY_MATRIX)

    def test_constructor(self) -> None:
        bounding_volume_sphere = BoundingVolumeSphere()
        self.assertIs(bounding_volume_sphere._sphere, None)

    def test_from_list(self) -> None:
        bounding_volume_sphere = BoundingVolumeSphere.from_list(DUMMY_MATRIX)
        assert_array_equal(bounding_volume_sphere._sphere, np.array(DUMMY_MATRIX))  # type: ignore [arg-type]

    def test_set_from_invalid_list(self) -> None:
        BoundingVolumeSphere()

        # Empty list
        bounding_volume_list: List[float] = []
        with self.assertRaises(ValueError):
            BoundingVolumeSphere.from_list(bounding_volume_list)

        # Too small list
        with self.assertRaises(ValueError):
            BoundingVolumeSphere.from_list(DUMMY_MATRIX[:-1])

        # Too long list
        with self.assertRaises(ValueError):
            BoundingVolumeSphere.from_list(DUMMY_MATRIX + [13])

        # Not only number
        with self.assertRaises(ValueError):
            BoundingVolumeSphere.from_list(DUMMY_MATRIX[:-1] + ["a"])

        with self.assertRaises(ValueError):
            BoundingVolumeSphere.from_list(DUMMY_MATRIX[:-1] + [[1]])

    def test_is_only_sphere(self) -> None:
        bounding_volume_sphere = BoundingVolumeSphere()
        self.assertTrue(bounding_volume_sphere.is_sphere())
        self.assertFalse(bounding_volume_sphere.is_region())
        self.assertFalse(bounding_volume_sphere.is_box())

    def test_get_center(self) -> None:
        bounding_volume_sphere = BoundingVolumeSphere()
        with self.assertRaises(AttributeError):
            bounding_volume_sphere.get_center()

        bounding_volume_sphere = TestBoundingVolumeSphere.build_sphere_sample()
        assert_array_equal(bounding_volume_sphere.get_center(), [1, 1, 1])

    def test_translate(self) -> None:
        bounding_volume_sphere = BoundingVolumeSphere()
        with self.assertRaises(AttributeError):
            bounding_volume_sphere.translate(np.array([-1, -2, -3]))

        bounding_volume_sphere = TestBoundingVolumeSphere.build_sphere_sample()
        assert_array_equal(bounding_volume_sphere.get_center(), [1, 1, 1])

        bounding_volume_sphere.translate(np.array([-1, -2, -3]))
        # Should move only the center
        expected_result = [0, -1, -2, 2]
        assert_array_equal(bounding_volume_sphere._sphere, expected_result)  # type: ignore [arg-type]

    def test_transform(self) -> None:
        bounding_volume_sphere = TestBoundingVolumeSphere.build_sphere_sample()

        # Assert sphere hasn't changed after transformation with identity matrix
        transformer = np.identity(4)
        bounding_volume_sphere.transform(transformer)
        assert_array_equal(bounding_volume_sphere._sphere, DUMMY_MATRIX)  # type: ignore [arg-type]

        # Assert sphere is translated by [10, 10, 10] on X,Y, Z axis
        transformer[3, :3] = 10
        bounding_volume_sphere.transform(transformer)
        expected_result = [11, 11, 11, 2]
        assert_array_equal(bounding_volume_sphere._sphere, expected_result)  # type: ignore [arg-type]

        # Assert sphere is scaled by 10
        transformer = np.identity(4)
        transformer[1, 1] = 10
        bounding_volume_sphere = TestBoundingVolumeSphere.build_sphere_sample()
        bounding_volume_sphere.transform(transformer)
        expected_result = [1, 1, 1, 20]
        assert_array_equal(bounding_volume_sphere._sphere, expected_result)  # type: ignore [arg-type]

        # Assert sphere is "reversed"
        transformer = -np.identity(4)
        bounding_volume_sphere = TestBoundingVolumeSphere.build_sphere_sample()
        bounding_volume_sphere.transform(transformer)
        expected_result = [1, 1, 1, 2]
        assert_array_equal(bounding_volume_sphere._sphere, expected_result)  # type: ignore [arg-type]

    def test_get_corners(self) -> None:
        bounding_volume_sphere = BoundingVolumeSphere()
        with self.assertRaises(AttributeError):
            bounding_volume_sphere.get_corners()

        bounding_volume_sphere = TestBoundingVolumeSphere.build_sphere_sample()
        assert_array_equal(
            bounding_volume_sphere.get_corners(),
            [
                [3, 1, 1],
                [-1, 1, 1],
                [
                    1,
                    3,
                    1,
                ],
                [1, -1, 1],
                [1, 1, 3],
                [1, 1, -1],
            ],
        )

    def test_to_dict(self) -> None:
        bounding_volume_sphere = BoundingVolumeSphere()
        with self.assertRaises(AttributeError):
            bounding_volume_sphere.to_dict()

        self.assertDictEqual(
            TestBoundingVolumeSphere.build_sphere_sample().to_dict(),
            {"sphere": DUMMY_MATRIX},
        )

    def test_add_undefined_spheres(self) -> None:
        bounding_volume_sphere_1 = BoundingVolumeSphere()
        bounding_volume_sphere_2 = BoundingVolumeSphere()

        bounding_volume_sphere_1.add(bounding_volume_sphere_2)

        self.assertIs(bounding_volume_sphere_1._sphere, None)
        self.assertIs(bounding_volume_sphere_2._sphere, None)

    def test_add_undefined_sphere_and_defined_sphere(self) -> None:
        # add undefined sphere to defined sphere
        bounding_volume_sphere_1 = TestBoundingVolumeSphere.build_sphere_sample()
        bounding_volume_sphere_2 = BoundingVolumeSphere()

        bounding_volume_sphere_1.add(bounding_volume_sphere_2)

        assert_array_equal(bounding_volume_sphere_1._sphere, DUMMY_MATRIX)  # type: ignore [arg-type]
        self.assertIs(bounding_volume_sphere_2._sphere, None)

        # add defined sphere to undefined sphere
        bounding_volume_sphere_2.add(bounding_volume_sphere_1)

        assert_array_equal(bounding_volume_sphere_1._sphere, bounding_volume_sphere_2._sphere)  # type: ignore [arg-type]

    def test_add_2_defined_sphere(self) -> None:
        sphere_list_1 = (2, 0, 0, 1)
        bounding_volume_sphere_1 = BoundingVolumeSphere.from_list(sphere_list_1)
        sphere_list_2 = (0, 0, 0, 2)
        bounding_volume_sphere_2 = BoundingVolumeSphere.from_list(sphere_list_2)

        bounding_volume_sphere_2.add(bounding_volume_sphere_1)
        expected_sphere = (0.5, 0, 0, 2.5)

        assert_array_equal(bounding_volume_sphere_1._sphere, sphere_list_1)  # type: ignore [arg-type]
        assert_array_equal(bounding_volume_sphere_2._sphere, expected_sphere)  # type: ignore [arg-type]

    def test_add_2_defined_sphere_reverse(self) -> None:
        sphere_list_1 = (2, 0, 0, 1)
        bounding_volume_sphere_1 = BoundingVolumeSphere.from_list(sphere_list_1)
        sphere_list_2 = (0, 0, 0, 2)
        bounding_volume_sphere_2 = BoundingVolumeSphere.from_list(sphere_list_2)

        bounding_volume_sphere_1.add(bounding_volume_sphere_2)
        expected_sphere = (0.5, 0, 0, 2.5)

        assert_array_equal(bounding_volume_sphere_2._sphere, sphere_list_2)  # type: ignore [arg-type]
        assert_array_equal(bounding_volume_sphere_1._sphere, expected_sphere)  # type: ignore [arg-type]

    def test_add_2_defined_sphere_disjoint(self) -> None:
        sphere_list_1 = (-100, 0, 0, 1)
        bounding_volume_sphere_1 = BoundingVolumeSphere.from_list(sphere_list_1)
        sphere_list_2 = (100, 0, 0, 1)
        bounding_volume_sphere_2 = BoundingVolumeSphere.from_list(sphere_list_2)

        bounding_volume_sphere_1.add(bounding_volume_sphere_2)
        expected_sphere = (0, 0, 0, 101)

        assert_array_equal(bounding_volume_sphere_2._sphere, sphere_list_2)  # type: ignore [arg-type]
        assert_array_equal(bounding_volume_sphere_1._sphere, expected_sphere)  # type: ignore [arg-type]

    def test_add_2_defined_sphere_disjoint_2(self) -> None:
        sphere_list_1 = (0, -100, 0, 1)
        bounding_volume_sphere_1 = BoundingVolumeSphere.from_list(sphere_list_1)
        sphere_list_2 = (0, 100, 0, 1)
        bounding_volume_sphere_2 = BoundingVolumeSphere.from_list(sphere_list_2)

        bounding_volume_sphere_1.add(bounding_volume_sphere_2)
        expected_sphere = (0, 0, 0, 101)

        assert_array_equal(bounding_volume_sphere_2._sphere, sphere_list_2)  # type: ignore [arg-type]
        assert_array_equal(bounding_volume_sphere_1._sphere, expected_sphere)  # type: ignore [arg-type]

    def test_add_2_defined_sphere_diag(self) -> None:
        sphere_list_1 = (0, 0, 0, 1)
        bounding_volume_sphere_1 = BoundingVolumeSphere.from_list(sphere_list_1)
        sphere_list_2 = (1, 1, 1, 1)
        bounding_volume_sphere_2 = BoundingVolumeSphere.from_list(sphere_list_2)

        bounding_volume_sphere_1.add(bounding_volume_sphere_2)
        expected_sphere = (0.5, 0.5, 0.5, 1.5)

        assert_array_equal(bounding_volume_sphere_2._sphere, sphere_list_2)  # type: ignore [arg-type]
        assert_array_equal(bounding_volume_sphere_1._sphere, expected_sphere)  # type: ignore [arg-type]

    def test_add_undefined_box_to_undefined_sphere(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        bounding_volume_sphere = BoundingVolumeSphere()

        bounding_volume_sphere.add(bounding_volume_box)

        self.assertIs(bounding_volume_box._box, None)
        self.assertIs(bounding_volume_sphere._sphere, None)

    def test_add_undefined_box_to_defined_sphere(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        bounding_volume_sphere = TestBoundingVolumeSphere.build_sphere_sample()

        bounding_volume_sphere.add(bounding_volume_box)

        assert_array_equal(bounding_volume_sphere._sphere, DUMMY_MATRIX)  # type: ignore [arg-type]
        self.assertIs(bounding_volume_box._box, None)

    def test_add_defined_box_to_undefined_sphere(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        box_list = (
            0,
            0,
            0,
            1 / np.sqrt(3),
            0,
            0,
            0,
            1 / np.sqrt(3),
            0,
            0,
            0,
            1 / np.sqrt(3),
        )
        bounding_volume_box.set_from_list(box_list)
        bounding_volume_sphere = BoundingVolumeSphere()

        bounding_volume_sphere.add(bounding_volume_box)

        assert_array_equal(bounding_volume_sphere._sphere, (0, 0, 0, 1))  # type: ignore [arg-type]
        assert_array_equal(bounding_volume_box._box, box_list)  # type: ignore [arg-type]

    def test_add_defined_box_to_defined_sphere(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        box_list = (0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1)
        bounding_volume_box.set_from_list(box_list)
        bounding_volume_sphere = BoundingVolumeSphere.from_list((3, 0, 0, 2))

        bounding_volume_sphere.add(bounding_volume_box)

        assert_array_almost_equal(bounding_volume_sphere._sphere, (1.942809, -0.264298, -0.264298, 3.12132), decimal=5)  # type: ignore [arg-type]
        assert_array_equal(bounding_volume_box._box, box_list)  # type: ignore [arg-type]


if __name__ == "__main__":
    unittest.main()
