"""The parametric Draft Array."""

import math
import unittest

from tests import _path  # noqa: F401

import FreeCAD as App

from draftmake.make_wire import make_rectangle
from draftmake.make_array import (
    make_ortho_array, make_polar_array, make_circular_array,
)
from draftobjects.array import rect_placements, polar_placements


def positions(obj):
    return [(round(p.Base.x, 6), round(p.Base.y, 6), round(p.Base.z, 6))
            for p in obj.PlacementList]


class TestOrthoArray(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)

    def test_count_is_the_product_of_the_three_numbers(self):
        a = make_ortho_array(self.rect, n_x=3, n_y=2, n_z=2, doc=self.doc)
        self.assertEqual(a.Count, 12)
        self.assertEqual(len(a.PlacementList), 12)

    def test_the_base_object_is_one_of_the_elements(self):
        a = make_ortho_array(self.rect, n_x=2, n_y=1, n_z=1, doc=self.doc)
        self.assertIn((0.0, 0.0, 0.0), positions(a))

    def test_elements_sit_on_the_interval_grid(self):
        a = make_ortho_array(self.rect, v_x=App.Vector(20, 0, 0),
                             v_y=App.Vector(0, 30, 0), n_x=2, n_y=2, n_z=1,
                             doc=self.doc)
        self.assertEqual(sorted(positions(a)),
                         sorted([(0, 0, 0), (0, 30, 0), (20, 0, 0), (20, 30, 0)]))

    def test_changing_a_parameter_reprices_the_array(self):
        a = make_ortho_array(self.rect, n_x=2, n_y=1, n_z=1, doc=self.doc)
        a.NumberX = 4
        self.doc.recompute()
        self.assertEqual(a.Count, 4)
        self.assertEqual(len(a.Shape.Children), 4)

    def test_the_shape_carries_one_copy_per_placement(self):
        a = make_ortho_array(self.rect, n_x=3, n_y=1, n_z=1, doc=self.doc)
        self.assertEqual(len(a.Shape.Children), a.Count)

    def test_moving_the_base_moves_every_element(self):
        a = make_ortho_array(self.rect, n_x=2, n_y=1, n_z=1, doc=self.doc)
        self.rect.Placement = App.Placement(App.Vector(0, 0, 9), App.Rotation())
        self.doc.recompute()
        for p in a.PlacementList:
            self.assertAlmostEqual(p.Base.z, 9)

    def test_rect_placements_is_pure(self):
        pls = rect_placements(App.Placement(), App.Vector(10, 0, 0),
                              App.Vector(0, 10, 0), App.Vector(0, 0, 10), 2, 2, 1)
        self.assertEqual(len(pls), 4)


class TestPolarArray(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)
        self.rect.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.recompute()

    def test_a_full_circle_of_four_puts_one_element_every_ninety_degrees(self):
        a = make_polar_array(self.rect, number=4, angle=360, doc=self.doc)
        self.assertEqual(a.Count, 4)
        got = sorted((round(p.Base.x, 6), round(p.Base.y, 6)) for p in a.PlacementList)
        want = sorted([(100, 0), (0, 100), (-100, 0), (-0, -100)])
        for (gx, gy), (wx, wy) in zip(got, want):
            self.assertAlmostEqual(gx, wx, places=6)
            self.assertAlmostEqual(gy, wy, places=6)

    def test_every_element_keeps_its_distance_from_the_centre(self):
        a = make_polar_array(self.rect, number=7, angle=360, doc=self.doc)
        for p in a.PlacementList:
            self.assertAlmostEqual(p.Base.Length, 100, places=6)

    def test_a_partial_sweep_puts_the_last_element_on_the_far_end(self):
        a = make_polar_array(self.rect, number=3, angle=90, doc=self.doc)
        self.assertEqual(a.Count, 3)
        angles = sorted(round(math.degrees(p.Rotation.Angle), 6) for p in a.PlacementList)
        self.assertEqual(angles, [0.0, 45.0, 90.0])

    def test_the_elements_are_turned_as_well_as_moved(self):
        a = make_polar_array(self.rect, number=4, angle=360, doc=self.doc)
        turned = [round(math.degrees(p.Rotation.Angle), 6) for p in a.PlacementList]
        self.assertIn(90.0, turned)

    def test_an_interval_along_the_axis_lifts_each_successive_element(self):
        a = make_polar_array(self.rect, number=4, angle=360,
                             interval_axis=App.Vector(0, 0, 10), doc=self.doc)
        self.assertEqual(sorted(round(p.Base.z, 6) for p in a.PlacementList),
                         [0.0, 10.0, 20.0, 30.0])

    def test_a_centre_away_from_the_origin_is_respected(self):
        a = make_polar_array(self.rect, number=2, angle=360,
                             center=App.Vector(50, 0, 0), doc=self.doc)
        self.assertTrue(a.PlacementList[1].Base.isEqual(App.Vector(0, 0, 0), 1e-6))

    def test_polar_placements_is_pure(self):
        pls = polar_placements(App.Placement(App.Vector(10, 0, 0), App.Rotation()),
                               App.Vector(0, 0, 0), 360, 4,
                               App.Vector(0, 0, 1), App.Vector(0, 0, 0))
        self.assertEqual(len(pls), 4)


class TestDerivedStateFollowsTheBase(unittest.TestCase):
    """Spec: Count and PlacementList are derived; after ANY recompute they must
    describe the shape the array is actually showing. A change to the array's
    own placement alone may skip the rebuild (nothing derived depends on it),
    but only when nothing the array is derived from has changed as well."""

    def setUp(self):
        self.doc = App.newDocument("derived")
        App.ActiveDocument = self.doc
        self.base = make_rectangle(4, 4, doc=self.doc)
        self.arr = make_ortho_array(self.base, v_x=App.Vector(50, 0, 0),
                                    n_x=2, n_y=1, n_z=1, doc=self.doc)
        self.builds = 0
        proxy = self.arr.Proxy
        real = proxy.buildShape

        def counting(*args, **kwargs):
            self.builds += 1
            return real(*args, **kwargs)
        proxy.buildShape = counting

    def _derived_z(self):
        return [round(p.Base.z, 9) for p in self.arr.PlacementList]

    def _shown(self):
        """World position of each copy's first corner, as the shape shows it."""
        sh = self.arr.Shape
        return [tuple(round(c, 9) for c in sh.Placement.multVec(ch.Points[0]))
                for ch in sh.Children]

    def _raise_the_base_for_real(self):
        self.base.Placement = App.Placement(App.Vector(0, 0, 9), App.Rotation())
        self.doc.recompute()

    def test_array_and_base_moved_before_one_recompute_shows_both_moves(self):
        self.arr.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.base.Placement = App.Placement(App.Vector(0, 0, 9), App.Rotation())
        self.doc.recompute()
        self.assertEqual(self._derived_z(), [9.0, 9.0])
        self.assertEqual(self._shown(), [(100.0, 0.0, 9.0), (150.0, 0.0, 9.0)])
        self.assertEqual(self.arr.Count, 2)

    def test_array_moved_and_base_reshaped_before_one_recompute_shows_the_new_shape(self):
        self.arr.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.base.Points = [App.Vector(0, 0, 0), App.Vector(8, 0, 0),
                            App.Vector(8, 8, 0), App.Vector(0, 8, 0)]
        self.doc.recompute()
        self.assertAlmostEqual(self.arr.Shape.Area, 2 * 64, places=9)

    def test_after_an_aborted_array_move_a_base_move_still_rebuilds_the_array(self):
        self.doc.openTransaction("move the array")
        self.arr.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.abortTransaction()
        self._raise_the_base_for_real()
        self.assertEqual(self._derived_z(), [9.0, 9.0])
        self.assertEqual(self._shown(), [(0.0, 0.0, 9.0), (50.0, 0.0, 9.0)])

    def test_after_an_undone_array_move_a_base_move_still_rebuilds_the_array(self):
        self.doc.openTransaction("move the array")
        self.arr.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.commitTransaction()
        self.assertTrue(self.doc.undo())
        self._raise_the_base_for_real()
        self.assertEqual(self._derived_z(), [9.0, 9.0])
        self.assertEqual(self._shown(), [(0.0, 0.0, 9.0), (50.0, 0.0, 9.0)])

    def test_after_a_preview_cancelled_with_recomputes_frozen_a_base_move_still_rebuilds(self):
        from draftfunctions.preview import begin_preview
        s = begin_preview(self.arr)
        self.doc.RecomputesFrozen = True
        s.move(App.Vector(100, 0, 0))
        s.cancel()
        self.doc.RecomputesFrozen = False
        self._raise_the_base_for_real()
        self.assertEqual(self._derived_z(), [9.0, 9.0])
        self.assertEqual(self._shown(), [(0.0, 0.0, 9.0), (50.0, 0.0, 9.0)])

    def test_moving_only_the_array_still_skips_the_rebuild(self):
        self.doc.recompute()
        self.builds = 0
        before = (self.arr.Count, [(tuple(p.Base), p.Rotation.Q) for p in self.arr.PlacementList])
        self.arr.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.recompute()
        self.assertEqual(self.builds, 0)
        self.assertEqual((self.arr.Count,
                          [(tuple(p.Base), p.Rotation.Q) for p in self.arr.PlacementList]),
                         before)
        # the shape still shows the move: it is placed by the array's placement
        self.assertEqual(self._shown(), [(100.0, 0.0, 0.0), (150.0, 0.0, 0.0)])

    def test_a_parameter_change_still_rebuilds(self):
        self.builds = 0
        self.arr.NumberX = 3
        self.doc.recompute()
        self.assertEqual(self.builds, 1)
        self.assertEqual(self.arr.Count, 3)


class TestCircularArray(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)

    def test_the_base_is_the_first_element(self):
        a = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                number=2, doc=self.doc)
        self.assertTrue(a.PlacementList[0].Base.isEqual(App.Vector(), 1e-9))

    def test_each_ring_sits_at_its_radius(self):
        a = make_circular_array(self.rect, r_distance=50, tan_distance=100,
                                number=3, doc=self.doc)
        radii = sorted({round(p.Base.Length, 3) for p in a.PlacementList})
        self.assertEqual(radii, [0.0, 50.0, 100.0])

    def test_symmetry_rounds_the_ring_population_down(self):
        plain = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                    number=2, symmetry=1, doc=self.doc)
        four = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                   number=2, symmetry=4, doc=self.doc)
        self.assertEqual((four.Count - 1) % 4, 0)
        self.assertLessEqual(four.Count, plain.Count)

    def test_a_ring_too_tight_to_hold_a_copy_is_skipped(self):
        a = make_circular_array(self.rect, r_distance=50, tan_distance=100000,
                                number=3, doc=self.doc)
        self.assertEqual(a.Count, 1)


if __name__ == "__main__":
    unittest.main()
