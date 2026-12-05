"""The preview session.

These cover what the session already does. The feature is not finished --
see TASK_SPECIFICATION.md.
"""

import math
import unittest

from tests import _path  # noqa: F401

import FreeCAD as App

from draftfunctions.move import move
from draftfunctions.preview import PreviewSession, begin_preview
from draftmake.make_array import make_ortho_array
from draftmake.make_wire import make_rectangle
from draftutils import gui_utils


def _state(doc):
    """Every object's placement, by name, rounded so two documents compare."""
    return {
        o.Name: (tuple(round(c, 9) for c in o.Placement.Base),
                 tuple(round(q, 9) for q in o.Placement.Rotation.Q))
        for o in doc.Objects
    }


def _grouped_scene():
    """A loose rectangle, and a group holding a rectangle and a nested group
    that holds another one. Nothing starts at the identity placement, so a
    transformation applied in the wrong frame shows up."""
    doc = App.newDocument("selection")
    App.ActiveDocument = doc
    loose = make_rectangle(10, 5, doc=doc)
    loose.Placement = App.Placement(App.Vector(0, 50, 0), App.Rotation(App.Vector(0, 0, 1), 15))
    group = doc.addObject("App::DocumentObjectGroup", "Group")
    inner = doc.addObject("App::DocumentObjectGroup", "Inner")
    child = make_rectangle(4, 4, doc=doc)
    child.Placement = App.Placement(App.Vector(7, 0, 0), App.Rotation())
    nested = make_rectangle(2, 2, doc=doc)
    nested.Placement = App.Placement(App.Vector(0, 0, 3), App.Rotation(App.Vector(1, 0, 0), 20))
    group.addObject(child)
    group.addObject(inner)
    inner.addObject(nested)
    doc.recompute()
    return doc, {"loose": loose, "group": group, "inner": inner,
                 "child": child, "nested": nested}


class TestPreviewSession(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.a = make_rectangle(10, 5, doc=self.doc)
        self.b = make_rectangle(4, 4, doc=self.doc)
        self.b.Placement = App.Placement(App.Vector(0, 50, 0), App.Rotation())
        self.doc.recompute()

    def test_a_session_needs_at_least_one_object(self):
        with self.assertRaises(ValueError):
            PreviewSession([])

    def test_a_new_session_is_active_and_shows_nothing_yet(self):
        s = begin_preview([self.a])
        self.assertTrue(s.is_active)
        self.assertTrue(s.transform.isIdentity())
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(), 1e-9))

    def test_the_originals_are_remembered(self):
        s = begin_preview([self.a, self.b])
        self.assertTrue(s.original_placement(self.b).Base.isEqual(App.Vector(0, 50, 0), 1e-9))

    def test_a_previewed_move_shows_on_every_object_in_the_set(self):
        s = begin_preview([self.a, self.b])
        s.move(App.Vector(10, 0, 0))
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(10, 0, 0), 1e-9))
        self.assertTrue(self.b.Placement.Base.isEqual(App.Vector(10, 50, 0), 1e-9))

    def test_a_previewed_rotation_turns_the_set_about_one_centre(self):
        s = begin_preview([self.a, self.b])
        s.rotate(90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        self.assertTrue(self.b.Placement.Base.isEqual(App.Vector(-50, 0, 0), 1e-6))

    def test_cancel_puts_the_previewed_objects_back(self):
        s = begin_preview([self.a, self.b])
        s.move(App.Vector(10, 0, 0))
        s.cancel()
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(), 1e-9))
        self.assertTrue(self.b.Placement.Base.isEqual(App.Vector(0, 50, 0), 1e-9))

    def test_cancel_ends_the_session(self):
        s = begin_preview([self.a])
        s.cancel()
        self.assertFalse(s.is_active)

    def test_cancel_is_safe_to_call_twice(self):
        s = begin_preview([self.a])
        s.move(App.Vector(10, 0, 0))
        s.cancel()
        s.cancel()
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(), 1e-9))

    def test_commit_ends_the_session(self):
        s = begin_preview([self.a])
        s.move(App.Vector(10, 0, 0))
        s.commit()
        self.assertFalse(s.is_active)

    def test_an_ended_session_refuses_further_transforms(self):
        s = begin_preview([self.a])
        s.commit()
        with self.assertRaises(RuntimeError):
            s.move(App.Vector(1, 0, 0))

    def test_commit_selects_what_it_committed(self):
        s = begin_preview([self.a, self.b])
        s.move(App.Vector(1, 0, 0))
        s.commit()
        self.assertEqual(gui_utils.get_selection(), [self.a, self.b])

    def test_a_session_over_one_object_is_accepted_without_a_list(self):
        s = begin_preview(self.a)
        self.assertEqual(s.objects, [self.a])


class TestASessionHoldsOneTransformation(unittest.TestCase):
    """Spec: a session holds one transformation, not a history of them.
    Setting a new one replaces the last; dragging a handle back and forth
    must not accumulate."""

    def setUp(self):
        self.doc = App.newDocument("one_transform")
        App.ActiveDocument = self.doc
        # off the origin and turned, so "the original" is not the identity
        self.start = App.Placement(App.Vector(5, 2, 0), App.Rotation(App.Vector(0, 0, 1), 15))
        self.a = make_rectangle(10, 5, doc=self.doc)
        self.a.Placement = self.start
        self.doc.recompute()

    def test_move_10_then_move_10_shows_a_move_of_10(self):
        s = begin_preview(self.a)
        s.move(App.Vector(10, 0, 0))
        s.move(App.Vector(10, 0, 0))
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(15, 2, 0), 1e-9),
                        self.a.Placement)

    def test_move_10_then_move_0_shows_the_original_placement_exactly(self):
        s = begin_preview(self.a)
        s.move(App.Vector(10, 0, 0))
        s.move(App.Vector(0, 0, 0))
        self.assertEqual(self.a.Placement.Base.x, self.start.Base.x)
        self.assertEqual(self.a.Placement.Base.y, self.start.Base.y)
        self.assertEqual(self.a.Placement.Base.z, self.start.Base.z)
        self.assertEqual(self.a.Placement.Rotation.Q, self.start.Rotation.Q)

    def test_move_then_rotate_shows_only_the_rotation(self):
        s = begin_preview(self.a)
        s.move(App.Vector(10, 0, 0))
        s.rotate(90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        turn = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), 90))
        want = turn * self.start  # (5, 2) turned a quarter about the origin is (-2, 5)
        self.assertTrue(want.Base.isEqual(App.Vector(-2, 5, 0), 1e-9))
        self.assertTrue(self.a.Placement.isSame(want, 1e-9), self.a.Placement)

    def test_an_array_on_a_previewed_base_shows_only_the_latest_transform(self):
        base = make_rectangle(4, 4, doc=self.doc)
        arr = make_ortho_array(base, v_x=App.Vector(50, 0, 0), n_x=2, n_y=1, n_z=1,
                               doc=self.doc)
        s = begin_preview(base)

        def copies():
            return [(round(p.Base.x, 9), round(p.Base.y, 9), round(p.Base.z, 9),
                     round(math.degrees(p.Rotation.Angle), 9)) for p in arr.PlacementList]

        s.move(App.Vector(10, 0, 0))
        self.assertEqual(copies(), [(10, 0, 0, 0), (60, 0, 0, 0)])
        s.move(App.Vector(10, 0, 0))
        self.assertEqual(copies(), [(10, 0, 0, 0), (60, 0, 0, 0)])
        s.rotate(90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        # base turned in place at the origin; ortho intervals stay on world X
        self.assertEqual(copies(), [(0, 0, 0, 90), (50, 0, 0, 90)])
        self.assertEqual(arr.Count, 2)


def _exact(placement):
    """A placement as plain numbers, for comparisons with no tolerance."""
    return (tuple(placement.Base), tuple(placement.Rotation.Q))


def _derived(arr):
    return arr.Count, [_exact(p) for p in arr.PlacementList]


class _SceneWithArray(unittest.TestCase):
    """A rectangle off the origin and turned, so "the original" is not the
    identity, and an array built on a second rectangle."""

    def setUp(self):
        self.doc = App.newDocument("commit")
        App.ActiveDocument = self.doc
        self.start = App.Placement(App.Vector(5, 2, 0), App.Rotation(App.Vector(0, 0, 1), 15))
        self.a = make_rectangle(10, 5, doc=self.doc)
        self.a.Placement = self.start
        self.base = make_rectangle(4, 4, doc=self.doc)
        self.base.Placement = App.Placement(App.Vector(0, 0, 2), App.Rotation())
        self.arr = make_ortho_array(self.base, v_x=App.Vector(50, 0, 0),
                                    n_x=2, n_y=1, n_z=1, doc=self.doc)
        self.doc.recompute()


class TestWhatIsCommittedIsWhatWasShown(_SceneWithArray):
    """Spec: what is committed is exactly what was shown. Not nearly; exactly."""

    def _shown_then_committed(self, drive):
        s = begin_preview(self.a)
        drive(s)
        shown = _exact(self.a.Placement)
        s.commit()
        return shown, _exact(self.a.Placement)

    def test_a_committed_move_is_exactly_the_move_shown(self):
        shown, committed = self._shown_then_committed(lambda s: s.move(App.Vector(10, 0, 0)))
        self.assertEqual(committed, shown)
        self.assertEqual(committed[0], (15.0, 2.0, 0.0))

    def test_a_committed_quarter_turn_turns_the_object_by_90_degrees_not_180(self):
        shown, committed = self._shown_then_committed(
            lambda s: s.rotate(90, App.Vector(0, 0, 0), App.Vector(0, 0, 1)))
        self.assertEqual(committed, shown)
        applied = self.a.Placement.multiply(self.start.inverse())
        self.assertAlmostEqual(math.degrees(applied.Rotation.Angle), 90, places=9)

    def test_move_then_rotate_commits_what_was_shown(self):
        def drive(s):
            s.move(App.Vector(10, 0, 0))
            s.rotate(90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        shown, committed = self._shown_then_committed(drive)
        self.assertEqual(committed, shown)

    def test_an_array_on_a_previewed_base_commits_the_copies_shown(self):
        s = begin_preview(self.base)
        s.move(App.Vector(10, 0, 0))
        shown = _derived(self.arr)
        s.commit()
        self.assertEqual(_derived(self.arr), shown)
        self.assertEqual(shown[0], 2)
        self.assertEqual([pl[0] for pl in shown[1]], [(10.0, 0.0, 2.0), (60.0, 0.0, 2.0)])


class TestACommittedSessionIsOneUndoStep(_SceneWithArray):
    """Spec: a committed session is one undoable step, and undoing it returns
    the document to the state it was in before the session opened."""

    def _everything(self):
        return {o.Name: _exact(o.Placement) for o in self.doc.Objects}, _derived(self.arr)

    def test_undo_after_commit_restores_placements_and_the_arrays_derived_state(self):
        before = self._everything()
        steps = list(self.doc.UndoNames)
        s = begin_preview([self.a, self.base], label="Drag")
        s.move(App.Vector(10, 0, 0))
        s.rotate(30, App.Vector(1, 1, 0), App.Vector(0, 0, 1))
        s.commit()
        self.assertEqual(self.doc.UndoNames, steps + ["Drag"])
        self.assertNotEqual(self._everything(), before)
        self.assertTrue(self.doc.undo())
        # no recompute in between: the derived state itself must come back
        self.assertEqual(self._everything(), before)
        self.assertEqual(self.doc.UndoNames, steps)

    def _zero_commit(self, drive):
        before = self._everything()
        steps = list(self.doc.UndoNames)
        s = begin_preview([self.a, self.base])
        drive(s)
        s.commit()
        self.assertEqual(self.doc.UndoNames, steps + ["Preview"])
        self.assertEqual(self._everything(), before)
        self.assertTrue(self.doc.undo())
        self.assertEqual(self._everything(), before)

    def test_a_zero_move_commits_as_one_undo_step_that_changes_nothing(self):
        self._zero_commit(lambda s: s.move(App.Vector(0, 0, 0)))

    def test_a_zero_rotation_commits_as_one_undo_step_that_changes_nothing(self):
        self._zero_commit(lambda s: s.rotate(0, App.Vector(3, 3, 0), App.Vector(0, 0, 1)))

    def test_opening_a_session_while_a_transaction_is_open_is_refused(self):
        self.doc.openTransaction("someone else's edit")
        with self.assertRaises(RuntimeError):
            begin_preview(self.a)
        # the transaction that was already open is untouched: aborting it
        # still returns to the state it was opened on
        self.a.Placement = App.Placement(App.Vector(99, 0, 0), App.Rotation())
        self.doc.abortTransaction()
        self.assertEqual(_exact(self.a.Placement), _exact(self.start))

    def test_a_second_session_on_the_same_document_is_refused_while_one_is_open(self):
        begin_preview(self.a)
        with self.assertRaises(RuntimeError):
            begin_preview(self.base)

    def test_a_session_can_be_opened_after_the_last_one_committed_or_cancelled(self):
        begin_preview(self.a).commit()
        s = begin_preview(self.a)
        s.cancel()
        begin_preview(self.a)  # must not raise


class TestCancelRestoresTheDocumentExactly(_SceneWithArray):
    """Spec: cancel restores the document exactly - placements and derived
    state both, including objects downstream of the ones being previewed.
    After a cancel there must be nothing left behind for a later recompute to
    trip over, and nothing on the undo stack."""

    def _array_as_shown(self):
        return (_exact(self.arr.Placement), _derived(self.arr),
                [tuple(p) for p in self.arr.Shape.Points])

    def _document(self):
        return ({o.Name: _exact(o.Placement) for o in self.doc.Objects},
                self._array_as_shown(), list(self.doc.UndoNames))

    @staticmethod
    def _pending(obj):
        return list(getattr(obj.Proxy, "props_changed", []))

    def _base_moves_for_real_and_the_array_follows(self):
        self.base.Placement = App.Placement(App.Vector(0, 0, 9), App.Rotation())
        self.doc.recompute()
        self.assertEqual([pl[0] for pl in _derived(self.arr)[1]],
                         [(0.0, 0.0, 9.0), (50.0, 0.0, 9.0)])
        self.assertEqual(len(self.arr.Shape.Children), 2)

    def test_cancel_after_previewing_a_base_restores_its_array_exactly_without_a_recompute(self):
        before = self._array_as_shown()
        s = begin_preview(self.base)
        s.rotate(30, App.Vector(7, 7, 0), App.Vector(0, 0, 1))
        self.assertNotEqual(self._array_as_shown(), before)  # the preview reached the array
        s.cancel()
        self.assertEqual(self._array_as_shown(), before)

    def test_after_cancelling_a_previewed_base_a_real_base_move_still_rebuilds_the_array(self):
        s = begin_preview(self.base)
        s.move(App.Vector(10, 0, 0))
        s.cancel()
        self._base_moves_for_real_and_the_array_follows()

    def test_cancel_after_previewing_the_array_leaves_no_pending_changes(self):
        s = begin_preview(self.arr)
        s.move(App.Vector(100, 0, 0))
        s.cancel()
        self.assertEqual(self._pending(self.arr), [])
        self.assertEqual(self._pending(self.base), [])
        self._base_moves_for_real_and_the_array_follows()

    def test_cancel_with_no_transform_set_changes_nothing(self):
        before = self._document()
        begin_preview([self.a, self.base, self.arr]).cancel()
        self.assertEqual(self._document(), before)

    def test_cancel_twice_changes_nothing_the_first_cancel_did_not(self):
        before = self._document()
        s = begin_preview([self.a, self.base, self.arr])
        s.move(App.Vector(10, 0, 0))
        s.cancel()
        s.cancel()
        self.assertEqual(self._document(), before)


class TestPreviewOfAnArrayAndItsBase(unittest.TestCase):
    """Decision (Finding 12): the preview uses the same selection rule as
    Draft move - an array's Base is dropped when the array is also selected -
    so previewing and committing a move gives exactly what move() gives."""

    VECTOR = App.Vector(10, 0, 0)

    @staticmethod
    def _scene():
        doc = App.newDocument("preview_array_and_base")
        App.ActiveDocument = doc
        base = make_rectangle(4, 4, doc=doc)
        arr = make_ortho_array(base, v_x=App.Vector(50, 0, 0), n_x=2, n_y=1, n_z=1, doc=doc)
        doc.recompute()
        return doc, arr, base

    @staticmethod
    def _state(doc, arr):
        return ({o.Name: _exact(o.Placement) for o in doc.Objects}, _derived(arr),
                [tuple(p) for p in arr.Shape.Points])

    def _what_move_gives(self):
        doc, arr, base = self._scene()
        move([arr, base], self.VECTOR)
        doc.recompute()
        return self._state(doc, arr)

    def test_shown_and_committed_equal_what_move_gives_and_undo_restores_both(self):
        want = self._what_move_gives()
        doc, arr, base = self._scene()
        before = self._state(doc, arr)
        s = begin_preview([arr, base])
        s.move(self.VECTOR)
        self.assertEqual(self._state(doc, arr), want)
        s.commit()
        self.assertEqual(self._state(doc, arr), want)
        self.assertEqual([pl[0] for pl in want[1][1]], [(0.0, 0.0, 0.0), (50.0, 0.0, 0.0)])
        self.assertTrue(doc.undo())
        self.assertEqual(self._state(doc, arr), before)


class TestOneObjectIsASetOfOne(unittest.TestCase):
    """Spec: one object behaves exactly like a set of one, including for a
    group. A group stands for its contents, as it does for Draft move."""

    MOVE_AND_TURN = App.Placement(App.Vector(3, 4, 0), App.Rotation(App.Vector(0, 0, 1), 30))

    def _shown(self, pick, transform):
        """Open a session over `pick(objects)`, show `transform`, and report
        what the session holds and what the document shows."""
        doc, objs = _grouped_scene()
        s = begin_preview(pick(objs))
        s.set_transform(transform)
        return sorted(o.Name for o in s.objects), _state(doc)

    def test_one_object_and_a_list_of_one_show_the_same_thing(self):
        self.assertEqual(self._shown(lambda o: o["loose"], self.MOVE_AND_TURN),
                         self._shown(lambda o: [o["loose"]], self.MOVE_AND_TURN))

    def test_a_group_and_a_list_holding_it_show_the_same_thing(self):
        self.assertEqual(self._shown(lambda o: o["group"], self.MOVE_AND_TURN),
                         self._shown(lambda o: [o["group"]], self.MOVE_AND_TURN))

    def test_a_group_given_alone_shows_the_transformation_on_all_its_contents(self):
        doc, objs = _grouped_scene()
        before = {k: App.Placement(objs[k].Placement) for k in ("child", "nested")}
        s = begin_preview(objs["group"])
        s.set_transform(self.MOVE_AND_TURN)
        for k in ("child", "nested"):
            want = self.MOVE_AND_TURN * before[k]
            self.assertTrue(objs[k].Placement.isSame(want, 1e-9), k)

    def test_a_previewed_group_shows_what_draft_move_does(self):
        # Draft move moves a group's contents and leaves the group's own
        # placement alone; previewing the same move must show the same thing,
        # whether the group comes alone or in a list.
        vector = App.Vector(3, 4, 0)
        doc, objs = _grouped_scene()
        move(objs["group"], vector)
        want = _state(doc)
        for pick in (lambda o: o["group"], lambda o: [o["group"]]):
            got = self._shown(pick, App.Placement(vector, App.Rotation()))[1]
            self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main()
