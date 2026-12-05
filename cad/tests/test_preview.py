"""The preview session.

These cover what the session already does. The feature is not finished --
see TASK_SPECIFICATION.md.
"""

import unittest

from tests import _path  # noqa: F401

import FreeCAD as App

from draftfunctions.move import move
from draftfunctions.preview import PreviewSession, begin_preview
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
