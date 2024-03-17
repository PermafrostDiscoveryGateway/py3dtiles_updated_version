import unittest
from typing import List

import numpy as np
from numpy.testing import assert_array_equal

from py3dtiles.tileset import BoundingVolumeBox

# fmt: off
DUMMY_MATRIX = [
    1, 2, 3,
    4, 5, 6,
    7, 8, 9,
    10, 11, 12,
]
# fmt: on


class TestBoundingVolumeBox(unittest.TestCase):
    @classmethod
    def build_box_sample(cls) -> BoundingVolumeBox:
        bounding_volume_box = BoundingVolumeBox()
        bounding_volume_box.set_from_list(DUMMY_MATRIX)
        return bounding_volume_box

    def test_constructor(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        self.assertIs(bounding_volume_box._box, None)

    def test_set_from_list(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        bounding_volume_box.set_from_list(DUMMY_MATRIX)
        box = bounding_volume_box._box
        assert_array_equal(box, np.array(DUMMY_MATRIX))  # type: ignore [arg-type]

    def test_set_from_invalid_list(self) -> None:
        bounding_volume_box = BoundingVolumeBox()

        # Empty list
        bounding_volume_list: List[float] = []
        with self.assertRaises(ValueError):
            bounding_volume_box.set_from_list(bounding_volume_list)
        self.assertIs(bounding_volume_box._box, None)

        # Too small list
        with self.assertRaises(ValueError):
            bounding_volume_box.set_from_list(DUMMY_MATRIX[:-1])
        self.assertIs(bounding_volume_box._box, None)

        # Too long list
        with self.assertRaises(ValueError):
            bounding_volume_box.set_from_list(DUMMY_MATRIX + [13])
        self.assertIs(bounding_volume_box._box, None)

        # Not only number
        with self.assertRaises(ValueError):
            bounding_volume_box.set_from_list(DUMMY_MATRIX[:-1] + ["a"])
        self.assertIs(bounding_volume_box._box, None)

        with self.assertRaises(ValueError):
            bounding_volume_box.set_from_list(DUMMY_MATRIX[:-1] + [[1]])
        self.assertIs(bounding_volume_box._box, None)

    def test_is_only_box(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        self.assertTrue(bounding_volume_box.is_box())
        self.assertFalse(bounding_volume_box.is_region())
        self.assertFalse(bounding_volume_box.is_sphere())

    def test_get_center(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        with self.assertRaises(AttributeError):
            bounding_volume_box.get_center()

        bounding_volume_box = TestBoundingVolumeBox.build_box_sample()
        assert_array_equal(bounding_volume_box.get_center(), [1, 2, 3])

    def test_translate(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        with self.assertRaises(AttributeError):
            bounding_volume_box.translate(np.array([-1, -2, -3]))

        bounding_volume_box = TestBoundingVolumeBox.build_box_sample()
        assert_array_equal(bounding_volume_box.get_center(), [1, 2, 3])

        bounding_volume_box.translate(np.array([-1, -2, -3]))
        # Should move only the center
        # fmt: off
        expected_result = [
            0, 0, 0,
            4, 5, 6,
            7, 8, 9,
            10, 11, 12,
        ]
        # fmt: on
        box = bounding_volume_box._box
        assert_array_equal(box, expected_result)  # type: ignore [arg-type]

    def test_transform(self) -> None:
        bounding_volume_box = TestBoundingVolumeBox.build_box_sample()

        # Assert box hasn't change after transformation with identity matrix
        transformer = np.identity(4)
        bounding_volume_box.transform(transformer)
        assert_array_equal(bounding_volume_box._box, DUMMY_MATRIX)  # type: ignore [arg-type]

        # Assert box is translated by [10, 10, 10] on X,Y, Z axis
        transformer[3, :3] = 10
        bounding_volume_box.transform(transformer)
        # fmt: off
        expected_result = [
            11, 12, 13,
            4, 5, 6,
            7, 8, 9,
            10, 11, 12,
        ]
        # fmt: on
        assert_array_equal(bounding_volume_box._box, expected_result)  # type: ignore [arg-type]

        # Assert box is reversed
        transformer = -np.identity(4)
        bounding_volume_box.transform(transformer)
        # fmt: off
        expected_result = [
            -11, -12, -13,
            -4, -5, -6,
            -7, -8, -9,
            -10, -11, -12,
        ]
        # fmt: on
        assert_array_equal(bounding_volume_box._box, expected_result)  # type: ignore [arg-type]

    def test_get_corners(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        with self.assertRaises(AttributeError):
            bounding_volume_box.get_corners()

        bounding_volume_box.set_from_list((10, 10, 10, 1, 0, 0, 0, 1, 0, 0, 0, 1))

        result = {tuple(row) for row in bounding_volume_box.get_corners()}

        self.assertEqual(
            result,
            {
                # top of box
                (9, 9, 11),
                (9, 11, 11),
                (11, 9, 11),
                (11, 11, 11),
                # bottom of box
                (9, 9, 9),
                (9, 11, 9),
                (11, 9, 9),
                (11, 11, 9),
            },
        )

    def test_get_canonical_as_array(self) -> None:
        pass

    def test_to_dict(self) -> None:
        bounding_volume_box = BoundingVolumeBox()
        with self.assertRaises(AttributeError):
            bounding_volume_box.to_dict()

        self.assertDictEqual(
            TestBoundingVolumeBox.build_box_sample().to_dict(),
            {"box": DUMMY_MATRIX},
        )

    def test_add(self) -> None:
        # 2 undefined box
        bounding_volume_box_1 = BoundingVolumeBox()
        bounding_volume_box_2 = BoundingVolumeBox()

        bounding_volume_box_1.add(bounding_volume_box_2)

        self.assertIs(bounding_volume_box_1._box, None)
        self.assertIs(bounding_volume_box_2._box, None)

        # add undefined box to defined box
        bounding_volume_box_1 = TestBoundingVolumeBox.build_box_sample()

        bounding_volume_box_1.add(bounding_volume_box_2)

        assert_array_equal(bounding_volume_box_1._box, DUMMY_MATRIX)  # type: ignore [arg-type]
        self.assertIs(bounding_volume_box_2._box, None)

        # add defined box to undefined box
        bounding_volume_box_2.add(bounding_volume_box_1)

        assert_array_equal(bounding_volume_box_1._box, bounding_volume_box_2._box)  # type: ignore [arg-type]

        # add 2 different boxes
        # fmt: off
        box_list_1 = (
            0, 0, 0,  # center
            1, 0, 0,  # x
            0, 1, 0,  # y
            0, 0, 1,  # z
        )
        bounding_volume_box_1.set_from_list(box_list_1)
        box_list_2 = (
            0, 0, 1,
            1, 0, 0,
            0, 1, 0,
            0, 0, 1,
        )
        bounding_volume_box_2.set_from_list(box_list_2)
        # fmt: on

        bounding_volume_box_2.add(bounding_volume_box_1)
        expected_box = (0, 0, 0.5, 1, 0, 0, 0, 1, 0, 0, 0, 1.5)

        assert_array_equal(bounding_volume_box_1._box, box_list_1)  # type: ignore [arg-type]
        assert_array_equal(bounding_volume_box_2._box, expected_box)  # type: ignore [arg-type]


if __name__ == "__main__":
    unittest.main()
