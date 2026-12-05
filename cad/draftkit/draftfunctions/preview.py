# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2026 FreeCAD Developers                                  *
# *   This program is free software under the LGPL; see LICENCE.             *
# ***************************************************************************
"""Previewable placement.

Move, Rotate and Scale each apply their transformation the moment they are
called. The interactive tools want to SHOW a transformation first and only
write it into the document when the user accepts it, and they want to do that
for a whole selection at once rather than one object at a time.

A `PreviewSession` holds a transformation over a set of objects. While the
session is open the document shows the transformed state; `commit` makes it
permanent as a single undoable step and `cancel` puts everything back.

STATUS: partially implemented. The session shows and commits a single
transformation over a plain list of objects. See TASK_SPECIFICATION.md for
the behaviour that is still owed.
"""

import FreeCAD as App

from draftutils import gui_utils
from draftutils import utils


class PreviewSession:
    """A transformation shown over a set of objects before it is committed."""

    def __init__(self, objects, label="Preview"):
        # One object is a set of one: both go through the same expansion, so
        # a group given alone stands for its contents exactly as `[group]` does.
        if not isinstance(objects, list):
            objects = [objects]
        self.objects = utils.filter_objects(utils.get_group_contents(objects))

        if not self.objects:
            raise ValueError("A preview needs at least one object.")

        # A group stays in the set (it is part of the selection) but, as with
        # Draft move, it is not transformed itself: its contents are.
        self._targets = [obj for obj in self.objects
                         if not obj.isDerivedFrom("App::DocumentObjectGroup")]

        self.label = label
        self.document = self.objects[0].Document

        # The undo step has to capture the document as it was BEFORE anything
        # is shown, so the transaction opens now and stays open for the whole
        # session. The document holds only one open transaction, so a session
        # refuses to start inside someone else's (or another session's): it
        # would silently replace it.
        if self.document.HasPendingTransaction:
            raise RuntimeError(
                "A transaction is already open on this document; "
                "finish it before opening a preview."
            )

        self.transform = App.Placement()
        self._originals = {obj.Name: App.Placement(obj.Placement) for obj in self.objects}
        self.document.openTransaction(self.label)
        self._active = True

    # -- state -------------------------------------------------------------
    @property
    def is_active(self):
        return self._active

    def original_placement(self, obj):
        """The placement `obj` had when the session opened."""
        return App.Placement(self._originals[obj.Name])

    def placements(self):
        """What the preview is currently showing, per object."""
        return {obj.Name: App.Placement(obj.Placement) for obj in self.objects}

    # -- driving the preview ----------------------------------------------
    def set_transform(self, placement):
        """Show `placement`, applied in global coordinates, over the set.

        A session holds one transformation: this one REPLACES the last, so
        every placement is computed from the one the object had when the
        session opened, never from what the previous preview left behind.
        """
        self._check_active()
        self.transform = App.Placement(placement)
        for obj in self._targets:
            obj.Placement = self.transform * self.original_placement(obj)
        self.document.recompute()
        return self

    def move(self, vector):
        """Show a translation by `vector`."""
        return self.set_transform(App.Placement(App.Vector(vector), App.Rotation()))

    def rotate(self, angle, center=App.Vector(0, 0, 0), axis=App.Vector(0, 0, 1)):
        """Show a rotation of `angle` degrees about `axis` through `center`."""
        return self.set_transform(
            App.Placement(App.Vector(0, 0, 0), App.Rotation(axis, angle), App.Vector(center))
        )

    # -- ending the session ------------------------------------------------
    def commit(self):
        """Keep what the preview is showing, as one undoable step.

        The placements already hold exactly what was shown, so nothing is
        written again. Committing the transaction opened with the session
        records one step whose undo returns to the pre-session document.
        """
        self._check_active()
        self.document.recompute()
        self.document.commitTransaction()
        self._active = False
        gui_utils.select(self.objects)
        return self.objects

    def cancel(self):
        """Put every object back the way it was when the session opened."""
        if not self._active:
            return self.objects
        # Aborting the session's transaction puts back the document as it was
        # at open and leaves nothing on the undo stack.
        self.document.abortTransaction()
        self._active = False
        return self.objects

    def _check_active(self):
        if not self._active:
            raise RuntimeError("This preview session has already ended.")


def begin_preview(objects, label="Preview"):
    """Open a preview session over `objects`."""
    return PreviewSession(objects, label=label)
