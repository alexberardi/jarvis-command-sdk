"""Board tiles: a command's tiles for the home screen's boards.

A command can offer tiles that people put on a board (jarvis-server
``docs/PACKAGE-TILES.md``): a forecast, today's events, the shopping list, "Dryer: 12 min left".
A tile sends **data in a shape core owns** (``value``, ``list``, ``status`` or ``chart``); the web
and the phone draw it. A package never draws its own UI.

Flow:
    command declares ``board_tiles``            → advertised in ``get_command_schema``
    a board shows the tile → the node calls ``get_tile_data(tile_id, params, request_info)``
    → the command's ``tile_data`` returns a :class:`ValueTile`, :class:`ListTile`,
      :class:`StatusTile`, :class:`ChartTile` or :class:`TileNotice` → its wire form goes to jarvisd, which caches it

Buttons on a tile work like notification buttons (P1): each names a ``@callback`` on the same
command, and a tap runs it as the person who tapped. A personal tile (``scope="personal"``)
gets the viewer's ``request_info`` and must return only the viewer's own data (P2); a viewer
who hasn't connected the account gets a :class:`TileNotice` ("Connect your calendar").
"""

from __future__ import annotations

import logging
import math
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Union

from .parameter import JarvisParameter

_log = logging.getLogger(__name__)


class TilesBackend(ABC):
    """The node runtime's side of :func:`tiles_changed`: tells jarvisd the command's tiles may
    show something new."""

    @abstractmethod
    def tiles_changed(self, command_name: str) -> None: ...


_tiles_backend: "TilesBackend | None" = None


def set_tiles_backend(backend: "TilesBackend | None") -> None:
    """Register the node runtime's tiles backend. Called once by the node runtime."""
    global _tiles_backend
    _tiles_backend = backend


def tiles_changed(command_name: str) -> None:
    """Say that ``command_name``'s board tiles may show something new (PACKAGE-TILES.md P9).

    The node tells jarvisd, which fetches the tiles someone is looking at within seconds instead
    of at their refresh time. Call it when the data changes outside one of the command's own
    runs (a run already says so): the dryer finishing, a delivery arriving. Never raises; without
    a node runtime (tests, Pantry review) it does nothing.
    """
    if _tiles_backend is None:
        return
    try:
        _tiles_backend.tiles_changed(command_name)
    except Exception as e:  # best effort: the tile still refreshes at its refresh time
        _log.warning("tiles_changed %s: tiles backend failed: %s", command_name, e)

TileShape = Literal["value", "list", "status", "chart"]
TileScope = Literal["household", "personal"]

# The sizes each shape may take on a board, the first the default (PACKAGE-TILES.md P3).
TILE_SHAPE_SIZES: dict[str, list[str]] = {
    "value": ["small", "wide"],
    "list": ["wide", "large"],
    "status": ["small", "wide"],
    "chart": ["wide", "large"],
}
TILE_MAX_BUTTONS = 2
TILE_LIST_ROWS = 5
TILE_REFRESH_DEFAULT = 15 * 60
TILE_REFRESH_MIN = 60
# Charts (jarvis-server docs/CHART-TILES.md C5, C7, C10): the kinds the apps draw, and the limits.
CHART_KINDS = ("line", "bar")
CHART_MAX_SERIES = 4
CHART_MAX_POINTS = 500

_TILE_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")


@dataclass
class BoardTile:
    """One tile a command offers (PACKAGE-TILES.md P4).

    Attributes:
        id: Stable within the command, lowercase (``forecast``); a board stores
            ``<command_name>.<id>``, so renaming it breaks boards that use it (P8).
        title: Shown in the builder and the add-tile list ("Forecast").
        description: One line for the board builder's model and catalog.
        shape: ``value``, ``list``, ``status`` or ``chart`` (P3).
        sizes: The board sizes it may take; default every size its shape allows.
        scope: ``household`` (the same for everyone) or ``personal`` (each viewer's own, P2).
        params: Settings a board gives the tile (a location, a list name), as
            :class:`JarvisParameter`; ``enum_values`` become the builder's choices.
        refresh_seconds: How long its data stays fresh; jarvisd fetches again after that,
            only while someone is looking (P5). At least 60.
        preview: Sample data for the store's listing (a :class:`ValueTile`, :class:`ListTile`,
            :class:`StatusTile` or :class:`ChartTile` of this shape), checked like ``tile_data``'s. Review runs
            offline, so the store shows this rather than calling ``tile_data``. Never sent to
            boards.
    """

    __forge_hints__ = {
        "role": "Declares one board tile a command offers (return a list of these from the board_tiles property)",
        "constructor": 'BoardTile(id, title, shape, description="", sizes=[], scope="household", params=[], refresh_seconds=900, preview=None)',
        "example": 'BoardTile(id="forecast", title="Forecast", shape="value", description="Today\'s weather for a place", params=[JarvisParameter("location", "string", required=True)], refresh_seconds=1800)',
        "tips": [
            "shape is value, list, status or chart; sizes default to every size the shape allows (value/status: small, wide; list/chart: wide, large)",
            "id is stable and lowercase: boards store '<command_name>.<id>', so renaming it breaks boards",
            "scope='personal' for data that belongs to one member (calendar, mail): tile_data then gets the viewer's request_info",
            "params are JarvisParameter; enum_values become the board builder's choices",
            "Implement tile_data(tile_id, params, request_info) on the command; it must be read-only",
            'Give preview=ValueTile(...) (or ListTile/StatusTile) with realistic sample data: the store shows it on the listing, e.g. preview=ValueTile(value="72°", label="Sunny", icon="weather-sunny")',
        ],
    }

    id: str
    title: str
    shape: TileShape
    description: str = ""
    sizes: list[str] = field(default_factory=list)
    scope: TileScope = "household"
    params: list[JarvisParameter] = field(default_factory=list)
    refresh_seconds: int = TILE_REFRESH_DEFAULT
    preview: Any = None  # TileData, defined below

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not _TILE_ID.match(self.id):
            raise ValueError(f"BoardTile id {self.id!r}: 1-40 of a-z, 0-9, '_' and '-', starting with a letter or digit")
        if not str(self.title).strip():
            raise ValueError(f"BoardTile '{self.id}': title must not be empty")
        if self.shape not in TILE_SHAPE_SIZES:
            raise ValueError(f"BoardTile '{self.id}': shape must be one of {sorted(TILE_SHAPE_SIZES)}, not {self.shape!r}")
        allowed = TILE_SHAPE_SIZES[self.shape]
        if not self.sizes:
            self.sizes = list(allowed)
        bad = [s for s in self.sizes if s not in allowed]
        if bad:
            raise ValueError(f"BoardTile '{self.id}': a {self.shape} tile's sizes are {allowed}, not {bad}")
        if len(set(self.sizes)) != len(self.sizes):
            raise ValueError(f"BoardTile '{self.id}': sizes repeat")
        if self.scope not in ("household", "personal"):
            raise ValueError(f"BoardTile '{self.id}': scope must be 'household' or 'personal', not {self.scope!r}")
        if not isinstance(self.refresh_seconds, int) or self.refresh_seconds < TILE_REFRESH_MIN:
            raise ValueError(f"BoardTile '{self.id}': refresh_seconds must be a whole number of at least {TILE_REFRESH_MIN}")
        names = [p.name for p in self.params]
        if len(set(names)) != len(names):
            raise ValueError(f"BoardTile '{self.id}': params repeat a name")

    def to_dict(self) -> dict[str, Any]:
        """Wire form advertised to jarvisd (which never imports the SDK)."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "shape": self.shape,
            "sizes": list(self.sizes),
            "scope": self.scope,
            "params": [p.to_dict() for p in self.params],
            "refresh_seconds": self.refresh_seconds,
        }

    def check_params(self, params: dict[str, Any] | None) -> dict[str, Any]:
        """The board's params for this tile, checked against :attr:`params` (required, enum,
        type), with defaults filled in. Raises ``ValueError`` naming the first problem."""
        given = dict(params or {})
        known = {p.name for p in self.params}
        unknown = sorted(k for k in given if k not in known)
        if unknown:
            raise ValueError(f"tile '{self.id}' has no param {unknown[0]!r}")
        out: dict[str, Any] = {}
        for p in self.params:
            if p.name not in given or given[p.name] in (None, ""):
                if p.required:
                    raise ValueError(f"tile '{self.id}' needs {p.name!r}")
                if p.default_value is not None:
                    out[p.name] = p.default_value
                continue
            ok, why = p.validate(given[p.name])
            if not ok:
                raise ValueError(f"tile '{self.id}', {p.name!r}: {why}")
            out[p.name] = given[p.name]
        return out


@dataclass
class TileButton:
    """A button on a tile (P1): a tap runs ``callback``, a ``@callback`` on the same command,
    with ``data``, as the person who tapped. Its result refreshes the tile."""

    __forge_hints__ = {
        "role": "A button on a board tile; a tap runs a @callback on the same command, as the person who tapped",
        "constructor": "TileButton(id, label, callback, data={}, sublabel=None, kind=None)",
        "example": 'TileButton(id="add-milk", label="Add milk", callback="add_item", data={"item": "milk"})',
        "tips": ["At most 2 per tile", "callback must name a @callback method on this command", "The callback's result refreshes the tile"],
    }

    id: str
    label: str
    callback: str
    data: dict[str, Any] = field(default_factory=dict)
    sublabel: str | None = None
    kind: str | None = None

    def __post_init__(self) -> None:
        if not str(self.id).strip() or not str(self.label).strip() or not str(self.callback).strip():
            raise ValueError("TileButton needs an id, a label and a callback")
        if not isinstance(self.data, dict):
            raise ValueError(f"TileButton '{self.id}': data must be a dict")

    def to_dict(self, command_name: str) -> dict[str, Any]:
        """The ``interactive_elements`` entry a notification button uses."""
        d: dict[str, Any] = {
            "id": self.id,
            "label": self.label,
            "command": command_name,
            "callback": self.callback,
            "data": dict(self.data),
            "navigation_type": "stack",
        }
        if self.sublabel:
            d["sublabel"] = self.sublabel
        if self.kind:
            d["kind"] = self.kind
        return d


@dataclass
class TileRow:
    """One row of a :class:`ListTile`, like a data-browser row (``RecordSummary``), with up to
    two buttons of its own (B3): "Bought" on a shopping item."""

    __forge_hints__ = {
        "role": "One row of a ListTile",
        "constructor": "TileRow(title, subtitle=None, icon=None, buttons=[])",
        "example": 'TileRow("Milk", buttons=[TileButton(id="bought-milk", label="Bought", callback="check_off", data={"item": "milk"})])',
        "tips": ["icon is a MaterialCommunityIcons name", "At most 2 buttons per row; each names a @callback on this command"],
    }

    title: str
    subtitle: str | None = None
    icon: str | None = None
    buttons: list[TileButton] = field(default_factory=list)

    def to_dict(self, command_name: str = "") -> dict[str, Any]:
        d: dict[str, Any] = {"title": self.title}
        if self.subtitle:
            d["subtitle"] = self.subtitle
        if self.icon:
            d["icon"] = self.icon
        if self.buttons:
            d["buttons"] = [b.to_dict(command_name) for b in self.buttons]
        return d


@dataclass
class ValueTile:
    """One large value with a label: "72°" / "Sunny", "3" / "packages arriving".
    Icons are MaterialCommunityIcons names, as for buttons and ``RecordSummary``."""

    __forge_hints__ = {
        "role": "tile_data result for a 'value' tile: one large value with a label",
        "constructor": "ValueTile(value, label, icon=None, detail=None, buttons=[])",
        "example": 'ValueTile(value="72°", label="Sunny", icon="weather-sunny", detail="H 78 · L 61")',
        "tips": ["Keep value short (a number, a temperature)", "icon is a MaterialCommunityIcons name"],
    }

    value: str
    label: str
    icon: str | None = None
    detail: str | None = None
    buttons: list[TileButton] = field(default_factory=list)
    shape: TileShape = field(default="value", init=False)

    def _body(self, command_name: str = "") -> dict[str, Any]:
        d: dict[str, Any] = {"value": str(self.value), "label": self.label}
        if self.icon:
            d["icon"] = self.icon
        if self.detail:
            d["detail"] = self.detail
        return d


@dataclass
class ListTile:
    """Up to five rows; more are counted as "and N more" (``more``, added to any rows beyond
    five)."""

    __forge_hints__ = {
        "role": "tile_data result for a 'list' tile: up to 5 rows and an 'and N more'",
        "constructor": "ListTile(rows, more=0, empty=None, buttons=[])",
        "example": 'ListTile(rows=[TileRow("Dentist", "2:30 PM", "calendar")], empty="Nothing today")',
        "tips": ["Rows past 5 are counted into more automatically", "empty is shown when rows is empty"],
    }

    rows: list[TileRow]
    more: int = 0
    empty: str | None = None  # shown when there are no rows ("Nothing today")
    buttons: list[TileButton] = field(default_factory=list)
    shape: TileShape = field(default="list", init=False)

    def _body(self, command_name: str = "") -> dict[str, Any]:
        if self.more < 0:
            raise ValueError("ListTile more must not be negative")
        d: dict[str, Any] = {
            "rows": [r.to_dict(command_name) for r in self.rows[:TILE_LIST_ROWS]],
            "more": self.more + max(0, len(self.rows) - TILE_LIST_ROWS),
        }
        if self.empty:
            d["empty"] = self.empty
        return d


@dataclass
class StatusTile:
    """A status line with an optional progress (0–1) or countdown: "Dryer", "12 min left".
    A countdown is ``ends_at``, a timezone-aware time, so the app counts down without asking
    again, and asks once when it reaches zero (P5)."""

    __forge_hints__ = {
        "role": "tile_data result for a 'status' tile: a status line with a progress or a countdown",
        "constructor": "StatusTile(title, status, icon=None, progress=None, ends_at=None, buttons=[])",
        "example": 'StatusTile(title="Dryer", status="Drying", icon="tumble-dryer", ends_at=datetime.now(timezone.utc) + timedelta(minutes=12))',
        "tips": ["progress is 0-1; ends_at is a timezone-aware datetime; give one or neither", "With ends_at the app counts down itself and asks again at zero"],
    }

    title: str
    status: str
    icon: str | None = None
    progress: float | None = None
    ends_at: datetime | None = None
    buttons: list[TileButton] = field(default_factory=list)
    shape: TileShape = field(default="status", init=False)

    def _body(self, command_name: str = "") -> dict[str, Any]:
        if self.progress is not None and self.ends_at is not None:
            raise ValueError("StatusTile takes a progress or an ends_at, not both")
        d: dict[str, Any] = {"title": self.title, "status": self.status}
        if self.icon:
            d["icon"] = self.icon
        if self.progress is not None:
            p = float(self.progress)
            if not 0.0 <= p <= 1.0:
                raise ValueError(f"StatusTile progress must be between 0 and 1, not {p}")
            d["progress"] = p
        if self.ends_at is not None:
            if self.ends_at.tzinfo is None:
                raise ValueError("StatusTile ends_at must be timezone-aware")
            d["ends_at"] = self.ends_at.isoformat()
        return d


@dataclass
class ChartSeries:
    """One line (or one set of bars) on a :class:`ChartTile`: a label and its points, each a
    ``(time, value)`` pair. ``time`` is a timezone-aware datetime; ``value`` a number, or
    ``None`` for no reading, which the chart draws as a gap, never a made-up value."""

    __forge_hints__ = {
        "role": "One series of a ChartTile: a label and (time, value) points",
        "constructor": "ChartSeries(label, points)",
        "example": 'ChartSeries("Temperature", [(datetime(2026, 12, 15, 9, tzinfo=timezone.utc), 41.5), ...])',
        "tips": ["times are timezone-aware datetimes", "None as a value is a gap", f"At most {CHART_MAX_POINTS} points"],
    }

    label: str
    points: list[tuple[datetime, float | None]]

    def to_dict(self) -> dict[str, Any]:
        if not str(self.label).strip():
            raise ValueError("ChartSeries needs a label")
        if len(self.points) > CHART_MAX_POINTS:
            raise ValueError(f"ChartSeries {self.label!r}: at most {CHART_MAX_POINTS} points, not {len(self.points)}")
        out: list[list[Any]] = []
        for p in self.points:
            if not isinstance(p, (tuple, list)) or len(p) != 2:
                raise ValueError(f"ChartSeries {self.label!r}: a point is a (time, value) pair, not {p!r}")
            t, v = p
            if not isinstance(t, datetime) or t.tzinfo is None:
                raise ValueError(f"ChartSeries {self.label!r}: point times must be timezone-aware datetimes, not {t!r}")
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)):
                raise ValueError(f"ChartSeries {self.label!r}: a value is a finite number or None, not {v!r}")
            out.append([int(t.timestamp() * 1000), None if v is None else float(v)])
        out.sort(key=lambda p: p[0])
        return {"label": self.label, "points": out}


@dataclass
class ChartTile:
    """A line or bar chart over time (jarvis-server docs/CHART-TILES.md): a forecast, a day's
    energy use. One unit for the whole chart, 1-4 series. The apps draw it the same way on the
    web and the phone; the package never sends chart-library settings, only the numbers."""

    __forge_hints__ = {
        "role": "tile_data result for a 'chart' tile: a line or bar chart of 1-4 series over time, in one unit",
        "constructor": "ChartTile(kind, unit, series, buttons=[])",
        "example": 'ChartTile(kind="line", unit="°F", series=[ChartSeries("Temperature", [(t, 41.5) for t in hours])])',
        "tips": [
            "kind is 'line' (values over time) or 'bar' (one value per hour or day)",
            "One unit per chart: put readings in different units on separate tiles",
            f"1-{CHART_MAX_SERIES} series, at most {CHART_MAX_POINTS} points each",
            "Give the tile a preview=ChartTile(...) with realistic sample data for the store",
        ],
    }

    kind: str
    unit: str
    series: list[ChartSeries]
    buttons: list[TileButton] = field(default_factory=list)
    shape: TileShape = field(default="chart", init=False)

    def _body(self, command_name: str = "") -> dict[str, Any]:
        if self.kind not in CHART_KINDS:
            raise ValueError(f"ChartTile kind must be one of {list(CHART_KINDS)}, not {self.kind!r}")
        if not isinstance(self.unit, str):
            raise ValueError("ChartTile unit must be a string (empty for a plain count)")
        if not 1 <= len(self.series) <= CHART_MAX_SERIES:
            raise ValueError(f"ChartTile takes 1-{CHART_MAX_SERIES} series, not {len(self.series)}")
        for s in self.series:
            if not isinstance(s, ChartSeries):
                raise ValueError(f"ChartTile series are ChartSeries, not {type(s).__name__}")
        return {"kind": self.kind, "unit": self.unit, "series": [s.to_dict() for s in self.series]}


@dataclass
class TileNotice:
    """A note in place of the tile's data, for any shape: "Connect your calendar to see your
    events" for a viewer without the account (P2), or "No forecast for that place"."""

    __forge_hints__ = {
        "role": "tile_data result in place of data: a short note, for any tile shape",
        "constructor": "TileNotice(message, buttons=[])",
        "example": 'TileNotice("Connect your calendar to see your events")',
        "tips": ["Use it when a personal tile's viewer has not connected the account; never show another member's data"],
    }

    message: str
    buttons: list[TileButton] = field(default_factory=list)
    shape: None = field(default=None, init=False)


TileData = Union[ValueTile, ListTile, StatusTile, ChartTile, TileNotice]


def tile_data_to_dict(tile: BoardTile, data: TileData, command_name: str, callbacks: set[str]) -> dict[str, Any]:
    """The wire form of ``data`` for ``tile``, checked: its shape is the tile's, at most two
    buttons, each naming one of ``callbacks``. Raises ``ValueError`` otherwise."""
    if not isinstance(data, (ValueTile, ListTile, StatusTile, ChartTile, TileNotice)):
        raise ValueError(f"tile '{tile.id}': tile_data returned {type(data).__name__}, not tile data")
    _check_buttons(tile, data.buttons, "", command_name, callbacks)
    if isinstance(data, ListTile):
        for r in data.rows[:TILE_LIST_ROWS]:
            _check_buttons(tile, r.buttons, f"row {r.title!r}: ", command_name, callbacks)
    buttons = [b.to_dict(command_name) for b in data.buttons]
    if isinstance(data, TileNotice):
        if not str(data.message).strip():
            raise ValueError(f"tile '{tile.id}': a TileNotice needs a message")
        return {"shape": tile.shape, "notice": data.message, "buttons": buttons}
    if data.shape != tile.shape:
        raise ValueError(f"tile '{tile.id}' is a {tile.shape} tile; tile_data returned a {data.shape}")
    return {"shape": data.shape, **data._body(command_name), "buttons": buttons}


def _check_buttons(tile: BoardTile, buttons: list[TileButton], where: str, command_name: str, callbacks: set[str]) -> None:
    """At most two, unique ids, each naming one of ``callbacks`` (a tile's, or one row's: B3)."""
    if len(buttons) > TILE_MAX_BUTTONS:
        raise ValueError(f"tile '{tile.id}': {where}at most {TILE_MAX_BUTTONS} buttons, not {len(buttons)}")
    for b in buttons:
        if not isinstance(b, TileButton):
            raise ValueError(f"tile '{tile.id}': {where}a button is {type(b).__name__}, not a TileButton")
    ids = [b.id for b in buttons]
    if len(set(ids)) != len(ids):
        raise ValueError(f"tile '{tile.id}': {where}button ids repeat")
    for b in buttons:
        if b.callback not in callbacks:
            raise ValueError(f"tile '{tile.id}': {where}button '{b.id}' names no @callback {b.callback!r} on '{command_name}'")
