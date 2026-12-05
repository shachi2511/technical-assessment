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

    # A polar array of one copy is the base alone, whatever angle it covers:
    # there is no second element to space the angle between.

    def test_one_copy_over_part_of_a_turn_is_the_base_alone(self):
        a = make_polar_array(self.rect, number=1, angle=180, doc=self.doc)
        self.assertEqual(a.Count, 1)
        self.assertTrue(a.PlacementList[0].isSame(self.rect.Placement, 0))
        self.assertEqual(len(a.Shape.Children), 1)

    def test_editing_three_copies_down_to_one_leaves_the_base_alone(self):
        a = make_polar_array(self.rect, number=3, angle=180, doc=self.doc)
        self.assertEqual(a.Count, 3)
        a.NumberPolar = 1
        self.doc.recompute()
        self.assertEqual(a.Count, 1)
        self.assertTrue(a.PlacementList[0].isSame(self.rect.Placement, 0))

    def test_one_copy_over_a_full_turn_is_the_base_alone(self):
        a = make_polar_array(self.rect, number=1, angle=360, doc=self.doc)
        self.assertEqual(a.Count, 1)
        self.assertTrue(a.PlacementList[0].isSame(self.rect.Placement, 0))

    def test_moving_a_one_copy_partial_array_does_not_raise(self):
        a = make_polar_array(self.rect, number=1, angle=180, doc=self.doc)
        a.Placement = App.Placement(App.Vector(0, 0, 7), App.Rotation())
        self.doc.recompute()
        self.assertEqual(a.Count, 1)
        sh = a.Shape
        self.assertEqual(round(sh.Placement.multVec(sh.Children[0].Points[0]).z, 9), 7.0)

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


class TestAComputedZeroIsAnAnswer(unittest.TestCase):
    """Spec: an array that derives no elements has derived an answer, and the
    derived properties have to say so: Count 0, an empty PlacementList, and a
    shape with no copies - never the previous answer left in place."""

    def setUp(self):
        self.doc = App.newDocument("zero")
        App.ActiveDocument = self.doc
        self.base = make_rectangle(4, 4, doc=self.doc)

    def assertShowsNothing(self, arr):
        self.assertEqual(arr.Count, 0)
        self.assertEqual(arr.PlacementList, [])
        self.assertIsNotNone(arr.Shape)
        self.assertEqual(len(arr.Shape.Children), 0)
        self.assertEqual(arr.Shape.Area, 0)

    def _ortho(self):
        return make_ortho_array(self.base, v_x=App.Vector(50, 0, 0), n_x=2, n_y=2, n_z=1,
                                doc=self.doc)

    def test_an_ortho_count_set_to_zero_in_any_direction_derives_no_copies(self):
        for name in ("NumberX", "NumberY", "NumberZ"):
            with self.subTest(name):
                arr = self._ortho()
                self.assertEqual(arr.Count, 4)
                setattr(arr, name, 0)
                self.doc.recompute()
                self.assertShowsNothing(arr)

    def test_an_ortho_array_created_with_zero_derives_no_copies(self):
        arr = make_ortho_array(self.base, n_x=0, n_y=2, n_z=1, doc=self.doc)
        self.assertShowsNothing(arr)

    def test_back_from_zero_the_array_derives_its_copies_again(self):
        arr = self._ortho()
        arr.NumberX = 0
        self.doc.recompute()
        arr.NumberX = 2
        self.doc.recompute()
        self.assertEqual(arr.Count, 4)
        self.assertEqual(sorted((round(p.Base.x, 9), round(p.Base.y, 9)) for p in arr.PlacementList),
                         [(0.0, 0.0), (0.0, 50.0), (50.0, 0.0), (50.0, 50.0)])
        self.assertEqual(len(arr.Shape.Children), 4)

    def test_a_polar_array_of_zero_derives_no_copies(self):
        # Decision (Finding 6): 0 means no elements, not "the base alone".
        for angle in (360, 90):
            with self.subTest(angle=angle):
                arr = make_polar_array(self.base, number=0, angle=angle, doc=self.doc)
                self.assertShowsNothing(arr)

    def test_a_circular_array_of_one_circle_is_the_base_alone(self):
        # "Number of concentric circles. The 'Base' object counts as one circle."
        arr = make_circular_array(self.base, r_distance=50, tan_distance=25,
                                  number=1, doc=self.doc)
        self.assertEqual(arr.Count, 1)
        self.assertTrue(arr.PlacementList[0].isSame(self.base.Placement, 0))

    def test_a_circular_array_of_zero_circles_derives_no_copies(self):
        # Zero circles is not even the one circle the Base counts as.
        arr = make_circular_array(self.base, r_distance=50, tan_distance=25,
                                  number=0, doc=self.doc)
        self.assertShowsNothing(arr)

    def test_moving_a_zero_count_array_shows_nothing_and_does_not_crash(self):
        arr = self._ortho()
        arr.NumberX = 0
        self.doc.recompute()
        arr.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.recompute()
        self.assertShowsNothing(arr)

    def test_undoing_a_change_to_zero_restores_the_copies(self):
        arr = self._ortho()
        before = (arr.Count, [(tuple(p.Base), p.Rotation.Q) for p in arr.PlacementList])
        self.doc.openTransaction("to zero")
        arr.NumberX = 0
        self.doc.recompute()
        self.doc.commitTransaction()
        self.assertShowsNothing(arr)
        self.assertTrue(self.doc.undo())
        self.assertEqual((arr.Count, [(tuple(p.Base), p.Rotation.Q) for p in arr.PlacementList]),
                         before)
        self.assertEqual(len(arr.Shape.Children), 4)

    # Decision: any count below 0 is treated as 0 - no elements.

    def test_a_negative_polar_count_derives_no_copies(self):
        for angle in (360, 90):
            with self.subTest(angle=angle):
                arr = make_polar_array(self.base, number=-1, angle=angle, doc=self.doc)
                self.assertShowsNothing(arr)

    def test_a_negative_circle_count_derives_no_copies(self):
        arr = make_circular_array(self.base, r_distance=50, tan_distance=25,
                                  number=-1, doc=self.doc)
        self.assertShowsNothing(arr)

    def test_a_negative_ortho_count_derives_no_copies(self):
        for name in ("NumberX", "NumberY", "NumberZ"):
            with self.subTest(name):
                arr = self._ortho()
                setattr(arr, name, -1)
                self.doc.recompute()
                self.assertShowsNothing(arr)

    def test_a_negative_count_survives_save_and_reopen_as_no_copies(self):
        arrays = [make_polar_array(self.base, number=-1, doc=self.doc),
                  make_circular_array(self.base, number=-1, doc=self.doc)]
        ortho = self._ortho()
        ortho.NumberX = -1
        arrays.append(ortho)
        self.doc.recompute()
        buf = self.doc.saveToBuffer()
        self.doc.restoreFromBuffer(buf)
        for arr in arrays:
            with self.subTest(arr.Name):
                again = self.doc.getObject(arr.Name)
                self.assertShowsNothing(again)
                again.touch()
                self.doc.recompute()
                self.assertShowsNothing(again)

    def test_a_zero_count_survives_save_and_reopen(self):
        arr = self._ortho()
        arr.NumberX = 0
        self.doc.recompute()
        buf = self.doc.saveToBuffer()
        self.doc.restoreFromBuffer(buf)
        again = self.doc.getObject(arr.Name)
        self.assertShowsNothing(again)
        self.doc.recompute()
        self.assertShowsNothing(again)


class TestReopeningAFile(unittest.TestCase):
    """base.py: the recorded property changes belong to the session that saved
    the file and mean nothing after a reopen, so onDocumentRestored drops
    them, and every subclass that overrides it chains up on every path."""

    def setUp(self):
        self.doc = App.newDocument("reopen")
        App.ActiveDocument = self.doc
        self.base = make_rectangle(4, 4, doc=self.doc)
        self.arr = make_ortho_array(self.base, v_x=App.Vector(50, 0, 0),
                                    n_x=2, n_y=1, n_z=1, doc=self.doc)

    def test_reopening_drops_the_changes_recorded_before_the_save(self):
        # a real way to leave a recorded change behind: an aborted move
        self.doc.openTransaction("move the array")
        self.arr.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.abortTransaction()
        self.assertEqual(self.arr.Proxy.props_changed, ["Placement"])
        self.doc.restoreFromBuffer(self.doc.saveToBuffer())
        again = self.doc.getObject(self.arr.Name)
        self.assertFalse(hasattr(again.Proxy, "props_changed"),
                         getattr(again.Proxy, "props_changed", None))

    def test_a_copied_array_records_its_own_changes_not_its_originals(self):
        # Copying goes through the same restore path (attach). The copy's
        # record of changes must be its own: a change recorded on one array
        # is not a change to the other.
        self.doc.openTransaction("move the array")
        self.arr.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.abortTransaction()
        self.assertEqual(self.arr.Proxy.props_changed, ["Placement"])
        copy = self.doc.copyObject(self.arr)
        self.assertFalse(hasattr(copy.Proxy, "props_changed"),
                         getattr(copy.Proxy, "props_changed", None))
        # (Copying currently also appends the copy's property set-up to the
        # ORIGINAL's list - Finding 16 - so only what happens after the copy
        # is compared here.)
        self.arr.NumberX = 3
        self.assertEqual(self.arr.Proxy.props_changed[-1], "NumberX")
        self.assertFalse(hasattr(copy.Proxy, "props_changed"),
                         getattr(copy.Proxy, "props_changed", None))
        original_before = list(self.arr.Proxy.props_changed)
        copy.NumberY = 2
        self.assertEqual(copy.Proxy.props_changed, ["NumberY"])
        self.assertEqual(self.arr.Proxy.props_changed, original_before)

    def test_a_file_from_an_older_build_gets_count_and_placementlist_filled_in(self):
        from draftutils import messages
        # what a pre-v0.21 file holds: no Count and no PlacementList
        self.arr.removeProperty("Count")
        self.arr.removeProperty("PlacementList")
        buf = self.doc.saveToBuffer()
        messages.clear()
        self.doc.restoreFromBuffer(buf)
        again = self.doc.getObject(self.arr.Name)
        self.assertEqual(again.Count, 2)
        self.assertEqual([(round(p.Base.x, 9), round(p.Base.y, 9)) for p in again.PlacementList],
                         [(0.0, 0.0), (50.0, 0.0)])
        self.assertEqual(again.getEditorMode("Count"), 1)  # read-only, as on a new array
        logged = [text for kind, text in messages.LOG if kind == "log"]
        self.assertIn("v0.21, " + again.Name + ", added property 'Count'", logged)
        self.assertIn("v1.1, " + again.Name + ", added hidden property 'PlacementList'", logged)
        self.assertFalse(hasattr(again.Proxy, "props_changed"))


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



def distance_from_axis(point, center, axis):
    """How far `point` is from the line through `center` along `axis`."""
    v = point.sub(center)
    a = App.Vector(axis).normalize()
    along = v.dot(a)
    return math.sqrt(max(0.0, v.Length ** 2 - along ** 2))


def ring_sizes(r_distance, tan_distance, circles):
    """Copies per ring, from the property's own description: as many as fit
    `tan_distance` apart on a circle of radius k * `r_distance`."""
    return [int(math.floor(2 * k * r_distance * math.pi / tan_distance))
            for k in range(1, circles)]


def rings_of(arr, sizes):
    """The array's copies split by ring; PlacementList[0] is the base."""
    out, i = [], 1
    for n in sizes:
        out.append(arr.PlacementList[i:i + n])
        i += n
    return out


class TestCircularArrayTurnsInWorldCoordinates(unittest.TestCase):
    """Center and Axis are read in WORLD coordinates, as upstream FreeCAD and
    polar_placements read them. Each ring-k copy is the base moved by
    k * RadialDistance, then turned about the axis through Center.

    Every base here is away from the identity placement: the old code agreed
    with this rule only for a base at the origin, not turned.

    The base is moved along axis x lead, where lead is (0,1,0), or (1,0,0)
    when the axis lies along Y. For axis Z that is -X; for axis X it is +Z.
    """

    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)

    def place(self, obj, placement):
        obj.Placement = placement
        self.doc.recompute()

    def test_an_off_axis_base_rings_at_the_moved_base_distance_from_the_axis(self):
        # Base at (100,0,0), R = 50, moved along -X: ring 1 from (50,0,0),
        # 50 from the axis; ring 2 from (0,0,0), on the axis.
        self.place(self.rect, App.Placement(App.Vector(100, 0, 0), App.Rotation()))
        arr = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                  number=3, doc=self.doc)
        sizes = ring_sizes(50, 25, 3)
        self.assertEqual(arr.Count, 1 + sum(sizes))
        for k, ring in enumerate(rings_of(arr, sizes), start=1):
            moved = App.Vector(100 - 50 * k, 0, 0)
            want = distance_from_axis(moved, App.Vector(), App.Vector(0, 0, 1))
            for pla in ring:
                self.assertAlmostEqual(
                    distance_from_axis(pla.Base, App.Vector(), App.Vector(0, 0, 1)),
                    want, places=9, msg="ring %d" % k)
                self.assertAlmostEqual(pla.Base.z, 0.0, places=9)
        self.assertEqual([round(distance_from_axis(r[0].Base, App.Vector(),
                                                   App.Vector(0, 0, 1)), 9)
                          for r in rings_of(arr, sizes)], [50.0, 0.0])

    def test_an_off_origin_centre_is_measured_from_that_centre(self):
        # Centre (30,40,0). Ring 1 moved base (50,0,0) is sqrt(20^2 + 40^2)
        # = 44.72 from the axis; ring 2 moved base (0,0,0) is 50.
        center = App.Vector(30, 40, 0)
        self.place(self.rect, App.Placement(App.Vector(100, 0, 0), App.Rotation()))
        arr = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                  number=3, center=center, doc=self.doc)
        sizes = ring_sizes(50, 25, 3)
        for k, ring in enumerate(rings_of(arr, sizes), start=1):
            want = distance_from_axis(App.Vector(100 - 50 * k, 0, 0), center,
                                      App.Vector(0, 0, 1))
            for pla in ring:
                self.assertAlmostEqual(
                    distance_from_axis(pla.Base, center, App.Vector(0, 0, 1)),
                    want, places=9, msg="ring %d" % k)
        self.assertAlmostEqual(math.hypot(20, 40), 44.72135955, places=8)

    def test_a_turned_base_keeps_its_height_and_each_copy_turns_by_its_ring_angle(self):
        base = App.Placement(App.Vector(0, 0, 0),
                             App.Rotation(App.Vector(1, 0, 0), 90))
        self.place(self.rect, base)
        arr = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                  number=3, doc=self.doc)
        sizes = ring_sizes(50, 25, 3)
        for k, (n, ring) in enumerate(zip(sizes, rings_of(arr, sizes)), start=1):
            for y, pla in enumerate(ring):
                self.assertAlmostEqual(pla.Base.z, base.Base.z, places=9,
                                       msg="ring %d copy %d" % (k, y))
                want = App.Rotation(App.Vector(0, 0, 1), y * 360.0 / n) * base.Rotation
                self.assertTrue(pla.Rotation.isSame(want, 1e-9),
                                "ring %d copy %d: %r" % (k, y, pla.Rotation))
                self.assertAlmostEqual(pla.Base.Length, 50 * k, places=9)

    def test_an_axis_along_x_keeps_every_copy_in_a_plane_across_x(self):
        # Base at (7,0,0) turned 30 deg about Z, so its own frame is not the
        # world's. Moved along +Z, then turned about X: x stays 7.
        self.place(self.rect, App.Placement(App.Vector(7, 0, 0),
                                            App.Rotation(App.Vector(0, 0, 1), 30)))
        axis = App.Vector(1, 0, 0)
        arr = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                  number=3, axis=axis, doc=self.doc)
        sizes = ring_sizes(50, 25, 3)
        for k, ring in enumerate(rings_of(arr, sizes), start=1):
            for pla in ring:
                self.assertAlmostEqual(pla.Base.x, 7.0, places=9, msg="ring %d" % k)
                self.assertAlmostEqual(distance_from_axis(pla.Base, App.Vector(), axis),
                                       50 * k, places=9, msg="ring %d" % k)

    def test_one_ring_equals_a_polar_array_on_the_moved_base(self):
        center = App.Vector(30, 40, 0)
        turn = App.Rotation(App.Vector(0, 0, 1), 30)
        self.place(self.rect, App.Placement(App.Vector(100, 0, 0), turn))
        circ = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                   number=2, center=center, doc=self.doc)
        n = ring_sizes(50, 25, 2)[0]
        self.assertEqual(circ.Count, 1 + n)

        moved = make_rectangle(10, 5, doc=self.doc)
        self.place(moved, App.Placement(App.Vector(50, 0, 0), turn))
        polar = make_polar_array(moved, number=n, angle=360, center=center,
                                 doc=self.doc)
        self.assertEqual(polar.Count, n)

        def key(p):
            return (round(p.Base.x, 6), round(p.Base.y, 6), round(p.Base.z, 6))
        ring = sorted(circ.PlacementList[1:], key=key)
        fan = sorted(polar.PlacementList, key=key)
        for got, want in zip(ring, fan):
            self.assertTrue(got.isSame(want, 1e-9), "%r != %r" % (got, want))


if __name__ == "__main__":
    unittest.main()
