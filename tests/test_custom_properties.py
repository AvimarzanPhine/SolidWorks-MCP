"""Integration tests for custom properties of the file and of a configuration.

Marked `solidworks` -- they need a running SolidWorks (auto-skipped otherwise).
"""

import os
import stat

import pytest

from solidworks_mcp.errors import SolidWorksError

pytestmark = pytest.mark.solidworks


def props(session, configuration=""):
    return {p["name"]: p for p in session.get_custom_properties(configuration)["properties"]}


def test_a_file_property_is_added_then_changed(part):
    added = part.set_custom_property("Description", "Bracket, left")
    assert added["created"] is True and added["value"] == "Bracket, left" and added["type"] == "text"
    changed = part.set_custom_property("Description", "Bracket, right")
    assert changed["created"] is False
    assert props(part)["Description"]["value"] == "Bracket, right"


def test_a_configuration_property_stays_on_its_configuration(part):
    first = part.list_configurations()["active"]
    part.set_custom_property("Revision", "B", configuration=first)
    assert props(part, first)["Revision"]["value"] == "B"
    assert "Revision" not in props(part), "a configuration's property leaked to the file"


def test_a_number_property_keeps_its_type(part):
    entry = part.set_custom_property("Quantity", 4, property_type="number")
    assert entry["type"] == "number" and entry["value"] == "4"


def test_a_linked_property_resolves_to_the_model_value(part):
    # a box 40x20x10 of the default 1000 kg/m^3 weighs 0.008 kg: SolidWorks resolves
    # it in the document's mass unit, 8 in a gram template (verified), 0.008 in kg
    part.add_box(40, 20, 10)
    title = part._model.GetTitle()
    entry = part.set_custom_property("Weight", f'"SW-Mass@{title}"')
    assert entry["value"] == f'"SW-Mass@{title}"'
    assert float(entry["resolved"]) in (pytest.approx(8.0, rel=1e-3), pytest.approx(0.008, rel=1e-3))


def test_an_unknown_property_type_is_refused(part):
    with pytest.raises(SolidWorksError, match="Unknown property type"):
        part.set_custom_property("Colour", "red", property_type="colour")


def test_properties_of_an_unknown_configuration_are_refused(part):
    with pytest.raises(SolidWorksError, match="No configuration"):
        part.get_custom_properties("Nope")


def test_a_read_only_file_refuses_a_property_change(sw, tmp_path):
    sw.new_part()
    sw.add_box(40, 20, 10)
    sw.set_custom_property("Description", "kept")
    path = sw.save_part(str(tmp_path / "locked_props.sldprt"))["path"]
    sw.close_part()
    os.chmod(path, stat.S_IREAD)
    try:
        sw.open_part(path)
        with pytest.raises(SolidWorksError, match="read-only"):
            sw.set_custom_property("Description", "changed")
        assert props(sw)["Description"]["value"] == "kept"
    finally:
        sw.close_part()
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
