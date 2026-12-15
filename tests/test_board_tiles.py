"""Board tiles (jarvis-server docs/PACKAGE-TILES.md): the BoardTile declaration, the three data
shapes and TileNotice, buttons that name @callbacks, IJarvisCommand.get_tile_data, and the
schema advertisement."""

from datetime import datetime, timedelta, timezone

import pytest

from jarvis_command_sdk import (
    BoardTile,
    CommandExample,
    CommandResponse,
    IJarvisCommand,
    JarvisParameter,
    ListTile,
    RequestInformation,
    StatusTile,
    TileButton,
    TileNotice,
    TileRow,
    ValueTile,
    callback,
)
from jarvis_command_sdk.forge import generate_spec


class _Base(IJarvisCommand):
    @property
    def command_name(self):
        return "shopping"

    @property
    def description(self):
        return "Shopping list"

    @property
    def parameters(self):
        return []

    @property
    def required_secrets(self):
        return []

    @property
    def keywords(self):
        return []

    def generate_prompt_examples(self):
        return [CommandExample("what's on the list", {}, is_primary=True)]

    def generate_adapter_examples(self):
        return self.generate_prompt_examples()

    def run(self, request_info, **kwargs):
        return CommandResponse.success_response({})


class Shopping(_Base):
    def __init__(self):
        self.returns = None
        self.calls = []

    @property
    def board_tiles(self):
        return [
            BoardTile(id="items", title="Shopping list", shape="list", description="What's on a list",
                      params=[JarvisParameter("list_name", "string", default="Groceries", enum_values=["Groceries", "Hardware"])]),
            BoardTile(id="count", title="Items to buy", shape="value", scope="personal", refresh_seconds=300),
        ]

    def tile_data(self, tile_id, params, request_info):
        self.calls.append((tile_id, params, request_info))
        return self.returns

    @callback("add_item")
    def add_item(self, data, request_info):
        return CommandResponse.success_response({})


def _req():
    return RequestInformation(voice_command="", conversation_id="c")


# ── BoardTile ───────────────────────────────────────────────────────────────


def test_a_tile_defaults_to_every_size_its_shape_allows():
    assert BoardTile(id="t", title="T", shape="value").sizes == ["small", "wide"]
    assert BoardTile(id="t", title="T", shape="list").sizes == ["wide", "large"]
    assert BoardTile(id="t", title="T", shape="status", sizes=["wide"]).sizes == ["wide"]


@pytest.mark.parametrize("kw, msg", [
    (dict(id="Forecast"), "a-z"),
    (dict(id="has space"), "a-z"),
    (dict(id=""), "a-z"),
    (dict(title=" "), "title"),
    (dict(shape="gauge"), "shape"),
    (dict(shape="list", sizes=["small"]), "sizes"),
    (dict(sizes=["small", "small"]), "repeat"),
    (dict(scope="everyone"), "scope"),
    (dict(refresh_seconds=10), "refresh_seconds"),
    (dict(params=[JarvisParameter("a", "string"), JarvisParameter("a", "string")]), "params repeat"),
])
def test_a_bad_declaration_is_refused_when_it_is_made(kw, msg):
    args = dict(id="t", title="T", shape="value") | kw
    with pytest.raises(ValueError, match=msg):
        BoardTile(**args)


def test_params_are_checked_and_defaults_filled():
    tile = Shopping().get_board_tiles()["items"]
    assert tile.check_params(None) == {"list_name": "Groceries"}
    assert tile.check_params({"list_name": "Hardware"}) == {"list_name": "Hardware"}
    with pytest.raises(ValueError, match="list_name"):
        tile.check_params({"list_name": "Toys"})
    with pytest.raises(ValueError, match="no param 'colour'"):
        tile.check_params({"colour": "red"})
    req = BoardTile(id="w", title="W", shape="value", params=[JarvisParameter("location", "string", required=True)])
    with pytest.raises(ValueError, match="needs 'location'"):
        req.check_params({})


def test_the_wire_form():
    assert Shopping().get_board_tiles()["count"].to_dict() == {
        "id": "count", "title": "Items to buy", "description": "", "shape": "value",
        "sizes": ["small", "wide"], "scope": "personal", "params": [], "refresh_seconds": 300,
    }


# ── get_tile_data ───────────────────────────────────────────────────────────


def test_a_list_tile_runs_with_checked_params_and_its_buttons_become_interactive_elements():
    cmd = Shopping()
    rows = [TileRow(f"item {i}") for i in range(7)]
    cmd.returns = ListTile(rows=rows, more=2, buttons=[TileButton(id="add", label="Add milk", callback="add_item", data={"item": "milk"})])
    req = _req()
    out = cmd.get_tile_data("items", {}, req)
    assert cmd.calls == [("items", {"list_name": "Groceries"}, req)]
    assert out["shape"] == "list"
    assert [r["title"] for r in out["rows"]] == [f"item {i}" for i in range(5)]
    assert out["more"] == 4  # two beyond five, plus the two it said
    assert out["buttons"] == [{"id": "add", "label": "Add milk", "command": "shopping", "callback": "add_item",
                               "data": {"item": "milk"}, "navigation_type": "stack"}]


def test_value_status_and_notice():
    cmd = Shopping()
    cmd.returns = ValueTile(value=3, label="to buy", icon="cart")
    assert cmd.get_tile_data("count", None, _req()) == {"shape": "value", "value": "3", "label": "to buy", "icon": "cart", "buttons": []}
    cmd.returns = TileNotice("Connect your list to see it")
    assert cmd.get_tile_data("count", None, _req()) == {"shape": "value", "notice": "Connect your list to see it", "buttons": []}

    ends = datetime(2026, 12, 14, 9, 30, tzinfo=timezone.utc)
    status = StatusTile(title="Dryer", status="Drying", ends_at=ends)
    tile = BoardTile(id="dryer", title="Dryer", shape="status")
    from jarvis_command_sdk.board_tiles import tile_data_to_dict
    assert tile_data_to_dict(tile, status, "laundry", set()) == {
        "shape": "status", "title": "Dryer", "status": "Drying", "ends_at": "2026-12-14T09:30:00+00:00", "buttons": []}
    assert tile_data_to_dict(tile, StatusTile(title="Printer", status="Printing", progress=0.4), "p", set())["progress"] == 0.4


@pytest.mark.parametrize("returns, msg", [
    (StatusTile(title="x", status="y"), "is a list tile"),
    ("a string", "not tile data"),
    (ListTile(rows=[], buttons=[TileButton(id=str(i), label="b", callback="add_item") for i in range(3)]), "at most 2"),
    (ListTile(rows=[], buttons=[TileButton(id="b", label="b", callback="add_item")] * 2), "repeat"),
    (ListTile(rows=[], buttons=[TileButton(id="b", label="b", callback="delete_everything")]), "no @callback"),
    (TileNotice(" "), "needs a message"),
])
def test_data_that_does_not_fit_the_tile_is_refused(returns, msg):
    cmd = Shopping()
    cmd.returns = returns
    with pytest.raises(ValueError, match=msg):
        cmd.get_tile_data("items", {}, _req())


def test_status_values_are_checked():
    from jarvis_command_sdk.board_tiles import tile_data_to_dict
    tile = BoardTile(id="s", title="S", shape="status")
    for bad, msg in [
        (StatusTile(title="x", status="y", progress=1.5), "between 0 and 1"),
        (StatusTile(title="x", status="y", ends_at=datetime(2026, 1, 1)), "timezone-aware"),
        (StatusTile(title="x", status="y", progress=0.5, ends_at=datetime.now(timezone.utc) + timedelta(minutes=1)), "not both"),
    ]:
        with pytest.raises(ValueError, match=msg):
            tile_data_to_dict(tile, bad, "c", set())


def test_an_unknown_tile_is_refused_and_tile_data_errors_pass_through():
    cmd = Shopping()
    with pytest.raises(ValueError, match="no board tile 'weather'"):
        cmd.get_tile_data("weather", {}, _req())

    class Broken(Shopping):
        def tile_data(self, tile_id, params, request_info):
            raise RuntimeError("the list service is down")

    with pytest.raises(RuntimeError, match="down"):
        Broken().get_tile_data("items", {}, _req())


# ── declaration checks and the schema ───────────────────────────────────────


def test_no_tiles_by_default_and_nothing_advertised():
    cmd = _Base()
    assert cmd.get_board_tiles() == {}
    assert "board_tiles" not in cmd.get_command_schema()


def test_tiles_are_advertised_in_the_schema():
    schema = Shopping().get_command_schema()
    assert [t["id"] for t in schema["board_tiles"]] == ["items", "count"]
    assert schema["board_tiles"][0]["params"][0]["name"] == "list_name"


def test_a_repeated_id_or_a_missing_tile_data_is_refused_but_never_sinks_the_command():
    class Twice(_Base):
        @property
        def board_tiles(self):
            return [BoardTile(id="a", title="A", shape="value")] * 2

        def tile_data(self, tile_id, params, request_info):
            return ValueTile("1", "x")

    class NoData(_Base):
        @property
        def board_tiles(self):
            return [BoardTile(id="a", title="A", shape="value")]

    class BadDeclaration(_Base):
        @property
        def board_tiles(self):
            return [BoardTile(id="Bad Id", title="A", shape="value")]

    with pytest.raises(ValueError, match="more than once"):
        Twice().get_board_tiles()
    with pytest.raises(ValueError, match="does not implement tile_data"):
        NoData().get_board_tiles()
    with pytest.raises(ValueError, match="a-z"):
        BadDeclaration().get_board_tiles()
    for cmd in (Twice(), NoData(), BadDeclaration()):
        schema = cmd.get_command_schema()  # the command still registers, without tiles
        assert schema["command_name"] == "shopping" and "board_tiles" not in schema


def test_the_forge_spec_documents_the_tile_types():
    spec = str(generate_spec())
    for name in ("BoardTile", "TileButton", "ValueTile", "ListTile", "StatusTile", "TileNotice", "TileRow"):
        assert name in spec


# ── preview (the store's sample) ────────────────────────────────────────────


class Previewed(Shopping):
    def __init__(self, preview, shape="value"):
        super().__init__()
        self.preview, self.shape = preview, shape

    @property
    def board_tiles(self):
        return [BoardTile(id="t", title="T", shape=self.shape, preview=self.preview)]


def test_a_preview_is_checked_and_given_in_its_wire_form():
    cmd = Previewed(ValueTile(value="72°", label="Sunny", icon="weather-sunny"))
    tile = cmd.get_board_tiles()["t"]
    assert cmd.get_tile_preview(tile) == {"shape": "value", "value": "72°", "label": "Sunny",
                                          "icon": "weather-sunny", "buttons": []}
    assert "preview" not in tile.to_dict()  # never sent to boards


def test_no_preview_is_none():
    cmd = Shopping()
    assert cmd.get_tile_preview(cmd.get_board_tiles()["items"]) is None


@pytest.mark.parametrize("preview, shape, msg", [
    (ListTile(rows=[]), "value", "is a value tile"),
    (TileNotice("Connect"), "value", "not a TileNotice"),
    (ValueTile(value="1", label="x", buttons=[TileButton(id="b", label="B", callback="nope")]), "value", "no @callback"),
    ("72°", "value", "not tile data"),
])
def test_a_bad_preview_fails_the_declaration(preview, shape, msg):
    with pytest.raises(ValueError, match=msg):
        Previewed(preview, shape).get_board_tiles()


def test_a_row_carries_its_own_buttons():
    cmd = Shopping()
    bought = TileButton(id="bought", label="Bought", callback="add_item", data={"item": "milk"})
    cmd.returns = ListTile(rows=[TileRow("Milk", buttons=[bought]), TileRow("Eggs")])
    out = cmd.get_tile_data("items", {}, _req())
    assert out["rows"][0]["buttons"] == [{"id": "bought", "label": "Bought", "command": "shopping", "callback": "add_item",
                                          "data": {"item": "milk"}, "navigation_type": "stack"}]
    assert "buttons" not in out["rows"][1]
    assert out["buttons"] == []


@pytest.mark.parametrize("buttons, msg", [
    ([TileButton(id=str(i), label="b", callback="add_item") for i in range(3)], "row 'Milk': at most 2"),
    ([TileButton(id="b", label="b", callback="add_item")] * 2, "row 'Milk': button ids repeat"),
    ([TileButton(id="b", label="b", callback="delete_everything")], "row 'Milk': button 'b' names no @callback"),
    (["not a button"], "not a TileButton"),
])
def test_a_rows_buttons_are_checked_as_the_tiles_are(buttons, msg):
    cmd = Shopping()
    cmd.returns = ListTile(rows=[TileRow("Milk", buttons=buttons)])
    with pytest.raises(ValueError, match=msg):
        cmd.get_tile_data("items", {}, _req())


def test_tiles_changed_reaches_the_backend_and_never_raises():
    from jarvis_command_sdk import TilesBackend, set_tiles_backend, tiles_changed

    heard = []

    class Recording(TilesBackend):
        def tiles_changed(self, command_name):
            heard.append(command_name)

    class Broken(TilesBackend):
        def tiles_changed(self, command_name):
            raise RuntimeError("pipe closed")

    try:
        tiles_changed("laundry")  # no backend: nothing
        set_tiles_backend(Recording())
        tiles_changed("laundry")
        Shopping().tiles_changed()
        assert heard == ["laundry", "shopping"]
        set_tiles_backend(Broken())
        tiles_changed("laundry")  # logged, not raised
    finally:
        set_tiles_backend(None)


# ── Charts (0.30.0, jarvis-server docs/CHART-TILES.md) ──────────────────────

from jarvis_command_sdk import ChartSeries, ChartTile  # noqa: E402

_T0 = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)


class Weather(_Base):
    def __init__(self, returns=None):
        self.returns = returns

    @property
    def command_name(self):
        return "weather"

    @property
    def board_tiles(self):
        sample = ChartTile("line", "°F", [ChartSeries("Temperature", [(_T0, 40.0), (_T0 + timedelta(hours=1), 42.5)])])
        return [BoardTile(id="hourly", title="Hourly forecast", shape="chart", preview=sample)]

    def tile_data(self, tile_id, params, request_info):
        return self.returns


def test_a_chart_tile_is_wide_or_large():
    assert BoardTile(id="c", title="C", shape="chart").sizes == ["wide", "large"]
    with pytest.raises(ValueError, match="sizes"):
        BoardTile(id="c", title="C", shape="chart", sizes=["small"])


def test_a_chart_goes_out_as_epoch_ms_points_sorted_with_gaps():
    later = _T0 + timedelta(hours=2)
    data = ChartTile("line", "°F", [
        ChartSeries("Bedroom", [(later, 68), (_T0, 66.5)]),
        ChartSeries("Outside", [(_T0, None), (later, 41)]),
    ])
    out = Weather(data).get_tile_data("hourly", {}, _req())
    ms = int(_T0.timestamp() * 1000)
    assert out == {
        "shape": "chart", "kind": "line", "unit": "°F", "buttons": [],
        "series": [
            {"label": "Bedroom", "points": [[ms, 66.5], [ms + 7_200_000, 68.0]]},
            {"label": "Outside", "points": [[ms, None], [ms + 7_200_000, 41.0]]},
        ],
    }


@pytest.mark.parametrize("data, msg", [
    (ChartTile("pie", "%", [ChartSeries("a", [])]), "kind"),
    (ChartTile("line", "°F", []), "1-4 series"),
    (ChartTile("line", "°F", [ChartSeries(str(i), []) for i in range(5)]), "1-4 series"),
    (ChartTile("line", "°F", [ChartSeries(" ", [])]), "label"),
    (ChartTile("line", "°F", [ChartSeries("a", [(_T0, 1.0)] * 501)]), "at most 500"),
    (ChartTile("line", "°F", [ChartSeries("a", [(datetime(2026, 12, 15), 1.0)])]), "timezone-aware"),
    (ChartTile("line", "°F", [ChartSeries("a", [(_T0, float("nan"))])]), "finite"),
    (ChartTile("line", "°F", [ChartSeries("a", [(_T0, "72")])]), "finite"),
    (ChartTile("line", "°F", [ChartSeries("a", [(_T0,)])]), "pair"),
    (ValueTile(value="72°", label="Sunny"), "chart tile"),
])
def test_a_bad_chart_is_refused(data, msg):
    with pytest.raises(ValueError, match=msg):
        Weather(data).get_tile_data("hourly", {}, _req())


def test_a_chart_preview_is_checked_and_sent_like_tile_data():
    cmd = Weather()
    preview = cmd.get_tile_preview(cmd.get_board_tiles()["hourly"])
    assert preview["shape"] == "chart" and preview["kind"] == "line"
    assert [p[1] for p in preview["series"][0]["points"]] == [40.0, 42.5]
