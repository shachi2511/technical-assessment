"""Move, rotate and scale."""

import math
import unittest

from tests import _path  # noqa: F401

import FreeCAD as App
import DraftVecUtils

from draftfunctions.move import move, move_vertex, move_edge, copy_moved_edge
from draftfunctions.rotate import rotate, rotate_edge, rotate_vector_from_center
from draftfunctions.scale import scale
from draftmake.make_array import make_ortho_array
from draftmake.make_wire import make_rectangle, make_wire
from draftutils import utils


class TestVecUtils(unittest.TestCase):
    def test_rotate(self):
        out = DraftVecUtils.rotate(App.Vector(1, 0, 0), math.pi / 2)
        self.assertTrue(out.isEqual(App.Vector(0, 1, 0), 1e-9))

    def test_rotate_by_zero_returns_the_input(self):
        v = App.Vector(1, 2, 3)
        self.assertIs(DraftVecUtils.rotate(v, 0), v)

    def test_isNull_rounds_before_comparing(self):
        self.assertTrue(DraftVecUtils.isNull(App.Vector(0, 0, 1e-9)))
        self.assertFalse(DraftVecUtils.isNull(App.Vector(0, 0, 0.1)))

    def test_angle_is_signed_by_the_normal(self):
        self.assertAlmostEqual(DraftVecUtils.angle(App.Vector(0, 1, 0)), -math.pi / 2)
        self.assertAlmostEqual(
            DraftVecUtils.angle(App.Vector(0, 1, 0), App.Vector(1, 0, 0),
                                App.Vector(0, 0, -1)),
            math.pi / 2)

    def test_scaleTo_leaves_a_null_vector_alone(self):
        self.assertEqual(DraftVecUtils.scaleTo(App.Vector(), 10), App.Vector())


class TestModifiers(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)

    def test_move(self):
        move(self.rect, App.Vector(3, 4, 0))
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(3, 4, 0), 1e-9))

    def test_move_copy_leaves_the_original_alone(self):
        copy = move(self.rect, App.Vector(3, 4, 0), copy=True)
        self.assertIsNot(copy, self.rect)
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(), 1e-9))
        self.assertTrue(copy.Placement.Base.isEqual(App.Vector(3, 4, 0), 1e-9))

    def test_move_refuses_a_vector_that_is_not_one(self):
        with self.assertRaises(TypeError):
            move(self.rect, (3, 4, 0))

    def test_move_of_an_empty_selection_is_a_no_op(self):
        self.assertIsNone(move([], App.Vector(1, 0, 0)))

    def test_rotate_about_the_origin(self):
        move(self.rect, App.Vector(10, 0, 0))
        rotate(self.rect, 90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        self.doc.recompute()
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(0, 10, 0), 1e-9))

    def test_rotate_about_the_objects_own_position_only_spins_it(self):
        move(self.rect, App.Vector(10, 0, 0))
        rotate(self.rect, 90, App.Vector(10, 0, 0), App.Vector(0, 0, 1))
        self.doc.recompute()
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(10, 0, 0), 1e-9))
        self.assertAlmostEqual(math.degrees(self.rect.Placement.Rotation.Angle), 90)

    def test_rotate_vector_from_center(self):
        out = rotate_vector_from_center(App.Vector(1, 0, 0), 180,
                                        App.Vector(0, 0, 1), App.Vector(0, 0, 0))
        self.assertTrue(out.isEqual(App.Vector(-1, 0, 0), 1e-9))

    def test_a_closed_wire_has_an_edge_that_wraps_to_the_first_point(self):
        self.assertTrue(utils.is_closed_edge(3, self.rect))
        self.assertFalse(utils.is_closed_edge(2, self.rect))

    def test_moving_the_closing_edge_moves_the_last_and_the_first_point(self):
        before = list(self.rect.Points)
        move_edge(self.rect, 3, App.Vector(0, 0, 7))
        self.doc.recompute()
        after = self.rect.Points
        self.assertEqual(after[3], before[3].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[0], before[0].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[1], before[1])
        self.assertEqual(after[2], before[2])

    def test_moving_an_interior_edge_moves_consecutive_points(self):
        before = list(self.rect.Points)
        move_edge(self.rect, 1, App.Vector(0, 0, 7))
        after = self.rect.Points
        self.assertEqual(after[1], before[1].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[2], before[2].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[0], before[0])

    def test_moving_a_vertex_works_in_the_objects_own_frame(self):
        self.rect.Placement = App.Placement(App.Vector(),
                                            App.Rotation(App.Vector(0, 0, 1), 90))
        move_vertex(self.rect, 0, App.Vector(0, 1, 0))
        # the object is turned 90 degrees, so a global +Y move is a local +X move
        self.assertTrue(self.rect.Points[0].isEqual(App.Vector(1, 0, 0), 1e-9))

    def test_copy_moved_edge_makes_a_line_between_the_moved_ends(self):
        line = copy_moved_edge(self.rect, 3, App.Vector(0, 0, 7))
        self.doc.recompute()
        self.assertAlmostEqual(line.Shape.Length, 5)

    def test_rotate_edge_turns_both_of_its_points(self):
        rotate_edge(self.rect, 0, 90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        self.doc.recompute()
        self.assertTrue(self.rect.Points[1].isEqual(App.Vector(0, 10, 0), 1e-9))

    def test_uniform_scale_of_a_wire_scales_its_points(self):
        scale(self.rect, App.Vector(2, 2, 1), App.Vector(0, 0, 0))
        self.doc.recompute()
        self.assertAlmostEqual(self.rect.Area, 200, places=6)

    def test_scale_copy_leaves_the_original_alone(self):
        copy = scale(self.rect, App.Vector(2, 2, 1), App.Vector(0, 0, 0), copy=True)
        self.doc.recompute()
        self.assertAlmostEqual(self.rect.Area, 50, places=6)
        self.assertAlmostEqual(copy.Area, 200, places=6)

    def test_a_group_moves_its_contents(self):
        group = self.doc.addObject("App::DocumentObjectGroup", "Group")
        other = make_rectangle(4, 4, doc=self.doc)
        group.addObject(other)
        move(group, App.Vector(0, 0, 5))
        self.assertTrue(other.Placement.Base.isEqual(App.Vector(0, 0, 5), 1e-9))


def copies_world(arr):
    """Each copy's placement in world coordinates: the array's own placement
    applied on top of the derived one."""
    return [arr.Placement.multiply(p) for p in arr.PlacementList]


def shown_points(arr):
    """Every point the array's shape shows, in world coordinates."""
    return [tuple(round(c, 9) for c in p) for p in arr.Shape.Points]


class TestAnArrayAndItsBaseSelectedTogether(unittest.TestCase):
    """Decision (Finding 12): an array's copies are derived from its Base, so
    a modifier given both would apply itself twice to every copy. The Base is
    dropped when an array built on it - directly or through other arrays - is
    also selected. A Base selected without its array stays modifiable."""

    def setUp(self):
        self.doc = App.newDocument("array_and_base")
        App.ActiveDocument = self.doc
        self.base = make_rectangle(4, 4, doc=self.doc)
        self.arr = make_ortho_array(self.base, v_x=App.Vector(50, 0, 0),
                                    n_x=2, n_y=1, n_z=1, doc=self.doc)

    def _corners(self):
        return [tuple(round(c, 9) for c in p.Base) for p in copies_world(self.arr)]

    def test_moving_array_and_base_moves_the_copies_once(self):
        move([self.arr, self.base], App.Vector(10, 0, 0))
        self.doc.recompute()
        self.assertEqual(self._corners(), [(10.0, 0.0, 0.0), (60.0, 0.0, 0.0)])
        self.assertTrue(self.base.Placement.isIdentity())

    def test_moving_base_and_array_in_the_other_order_moves_the_copies_once(self):
        move([self.base, self.arr], App.Vector(10, 0, 0))
        self.doc.recompute()
        self.assertEqual(self._corners(), [(10.0, 0.0, 0.0), (60.0, 0.0, 0.0)])
        self.assertTrue(self.base.Placement.isIdentity())

    def test_a_group_holding_array_and_base_moves_the_copies_once(self):
        group = self.doc.addObject("App::DocumentObjectGroup", "Group")
        group.addObject(self.base)
        group.addObject(self.arr)
        move(group, App.Vector(10, 0, 0))
        self.doc.recompute()
        self.assertEqual(self._corners(), [(10.0, 0.0, 0.0), (60.0, 0.0, 0.0)])
        self.assertTrue(self.base.Placement.isIdentity())

    def test_a_base_selected_alone_still_moves_and_its_copies_follow(self):
        move([self.base], App.Vector(10, 0, 0))
        self.doc.recompute()
        self.assertTrue(self.base.Placement.Base.isEqual(App.Vector(10, 0, 0), 1e-12))
        self.assertEqual(self._corners(), [(10.0, 0.0, 0.0), (60.0, 0.0, 0.0)])

    def test_rotating_array_and_base_turns_the_pattern_rigidly(self):
        # Rigidly: every copy ends exactly where a 90 degree turn about the
        # origin takes it, position AND orientation. So the copies, at (0,0,0)
        # and (50,0,0) unturned, end at (0,0,0) and (0,50,0), each turned 90
        # degrees; the spacing (50,0,0) becomes (0,50,0). Turning the base too
        # would turn every copy a second time (180 degrees in total).
        turn = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), 90))
        want = [turn.multiply(p) for p in copies_world(self.arr)]
        rotate([self.arr, self.base], 90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        self.doc.recompute()
        got = copies_world(self.arr)
        for g, w in zip(got, want):
            self.assertTrue(g.isSame(w, 1e-9), (g, w))
        self.assertEqual(self._corners(), [(0.0, 0.0, 0.0), (0.0, 50.0, 0.0)])
        self.assertTrue(self.base.Placement.isIdentity())

    def test_copying_array_and_base_is_unchanged_and_moves_the_new_copies_once(self):
        # With copy=True nothing is applied twice: the new array is built on
        # the ORIGINAL base, so the rule does not apply and both are copied,
        # as before.
        new = move([self.arr, self.base], App.Vector(10, 0, 0), copy=True)
        self.doc.recompute()
        self.assertEqual(len(new), 2)
        new_arr = [o for o in new if utils.get_type(o) == "Array"][0]
        self.assertEqual([tuple(round(c, 9) for c in p.Base) for p in copies_world(new_arr)],
                         [(10.0, 0.0, 0.0), (60.0, 0.0, 0.0)])
        self.assertTrue(self.base.Placement.isIdentity())


class TestAChainOfArraysSelectedTogether(unittest.TestCase):
    """Rule for chains: an object is dropped when ANY selected array is built
    on it, directly or through other arrays. With array2 built on array1 built
    on base, selecting all three moves array2 only: moving array1 or base would
    reach array2's copies a second time through the chain."""

    def setUp(self):
        self.doc = App.newDocument("chain")
        App.ActiveDocument = self.doc
        self.base = make_rectangle(4, 4, doc=self.doc)
        self.arr1 = make_ortho_array(self.base, v_x=App.Vector(50, 0, 0),
                                     n_x=2, n_y=1, n_z=1, doc=self.doc)
        self.arr2 = make_ortho_array(self.arr1, v_x=App.Vector(0, 0, 0),
                                     v_y=App.Vector(0, 100, 0), n_x=1, n_y=2, n_z=1,
                                     doc=self.doc)
        self.doc.recompute()

    def _moved_by_10(self, points):
        return [(x + 10.0, y, z) for x, y, z in points]

    def _check_only_arr2_moved(self, selection):
        arr2_before = shown_points(self.arr2)
        arr1_before = shown_points(self.arr1)
        self.assertEqual(len(arr2_before), 16)  # 2 x 2 copies of a 4-corner outline
        move(selection, App.Vector(10, 0, 0))
        self.doc.recompute()
        self.assertEqual(shown_points(self.arr2), self._moved_by_10(arr2_before))
        self.assertEqual(shown_points(self.arr1), arr1_before)
        self.assertTrue(self.arr1.Placement.isIdentity())
        self.assertTrue(self.base.Placement.isIdentity())
        self.assertTrue(self.arr2.Placement.Base.isEqual(App.Vector(10, 0, 0), 1e-12))

    def test_selecting_the_whole_chain_moves_only_the_last_array(self):
        self._check_only_arr2_moved([self.base, self.arr1, self.arr2])

    def test_a_base_further_down_the_chain_is_dropped_even_without_the_middle_array(self):
        self._check_only_arr2_moved([self.arr2, self.base])


class TestScaleWithAnArrayAndItsBase(unittest.TestCase):
    """Scale is NOT covered by the rule: it moves an array's placement but
    rescales a base's geometry, so the two do different, non-overlapping
    things and dropping the base would lose the resize."""

    def test_scaling_array_and_base_moves_the_pattern_and_resizes_each_copy(self):
        doc = App.newDocument("scale_both")
        App.ActiveDocument = doc
        base = make_rectangle(4, 4, doc=doc)
        arr = make_ortho_array(base, v_x=App.Vector(50, 0, 0), n_x=2, n_y=1, n_z=1, doc=doc)
        arr.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        doc.recompute()
        scale([arr, base], App.Vector(2, 2, 1), App.Vector(0, 0, 0))
        doc.recompute()
        sh = arr.Shape
        copies = []
        for ch in sh.Children:
            xs = [sh.Placement.multVec(p).x for p in ch.Points]
            copies.append((round(min(xs), 9), round(max(xs) - min(xs), 9)))
        # left edge moves with the array; width doubles with the base
        self.assertEqual(copies, [(200.0, 8.0), (250.0, 8.0)])


if __name__ == "__main__":
    unittest.main()
