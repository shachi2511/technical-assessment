"""Type checks and object helpers shared by the Draft functions."""

import FreeCAD as App

from draftutils.messages import _wrn


ARRAY_TYPES = ("Array", "PathArray", "PointArray")


def type_check(args_and_types, name="?"):
    """Check that each argument is an instance of the paired type."""
    for v, t in args_and_types:
        if not isinstance(v, t):
            _wrn(f"type_check[{name}]: {v} is not {t}")
            raise TypeError(name)


def get_type(obj):
    """The Draft type of an object, or its TypeId when it has no proxy.

    All objects have a `TypeId`, which names the C++ class. A scripted object
    also carries `Proxy.Type`, which is what distinguishes a Draft Wire from a
    Draft Circle when both are `Part::Part2DObjectPython`.
    """
    if not obj:
        return None
    proxy = getattr(obj, "Proxy", None)
    if proxy is not None and hasattr(proxy, "Type"):
        return proxy.Type
    if obj.isDerivedFrom("App::DocumentObjectGroup"):
        return "Group"
    return "Unknown"


def get_real_name(name):
    """Strip FreeCAD's numeric suffix from an internal name."""
    for i, char in enumerate(name):
        if char in "0123456789":
            return name[:i]
    return name


def is_closed_edge(edge_index, obj):
    """True when `edge_index` names the edge that closes a wire.

    A closed wire of N points has N edges; the last of them joins point N-1
    back to point 0. An open wire of N points has only N-1 edges, so this is
    never true for one.
    """
    return edge_index + 1 >= len(obj.Points)


def get_group_contents(objects):
    """Flatten groups into the objects they contain."""
    if not isinstance(objects, list):
        objects = [objects]
    out = []
    for obj in objects:
        if obj.isDerivedFrom("App::DocumentObjectGroup"):
            out.append(obj)
            out.extend(get_group_contents(obj.Group))
        else:
            out.append(obj)
    return out


def filter_objects(objects, copy=False, keep_array_bases=False):
    """Drop what a modifier must not act on directly.

    Duplicates are dropped, so nothing is modified twice.

    An array's copies are derived from its Base. A modifier given both an
    array and the object it is built on would reach every copy twice: once
    through the array's own placement and once through the Base. So an object
    is dropped when any selected array is built on it, directly or through
    other arrays (array2 on array1 on base: selecting all three keeps array2).
    An object selected without an array built on it is kept.

    Not applied when `copy` is set: the new array is still built on the
    original Base, so nothing is applied twice. `keep_array_bases` turns the
    rule off for a modifier whose effect on an array and on its Base do not
    overlap (scale moves an array but resizes a Base).
    """
    out = []
    for obj in objects:
        if obj in out:
            continue
        out.append(obj)
    if copy or keep_array_bases:
        return out

    built_on = set()
    for obj in out:
        node = obj
        while get_type(node) in ARRAY_TYPES:
            node = getattr(node, "Base", None)
            if node is None or node.Name in built_on:
                break
            built_on.add(node.Name)
    return [obj for obj in out if obj.Name not in built_on]


# Unused by move/rotate/scale/preview: it would refuse a Base selected alone, which stays movable.
def is_modification_allowed(obj):
    """False for an object whose placement is owned by something else."""
    for parent in obj.InList:
        if get_type(parent) in ARRAY_TYPES and getattr(parent, "Base", None) is obj:
            return False
    return True


# Unused by move/rotate/scale/preview: cancel restores dependents by aborting its transaction.
def dependents_of(objects):
    """Every object whose shape is derived, directly or transitively, from one
    of `objects`."""
    if not isinstance(objects, list):
        objects = [objects]
    seen = []
    frontier = list(objects)
    while frontier:
        current = frontier.pop()
        for parent in current.InList:
            if parent in seen or parent in objects:
                continue
            seen.append(parent)
            frontier.append(parent)
    return seen
