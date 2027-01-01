"""Anomaly encounters and per-archive Currency Wars data from the HSR SDK."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from hoyo.games.hsr.models.endgame import (
    AnomalyPeriodRecord,
    GameTime,
    Lineup,
    PeakBattle,
)
from pydantic import ValidationError

from ...i18n import tr


@dataclass(frozen=True)
class Encounter:
    """A boss or knight with the corresponding battle, if played."""

    title: str
    enemy: str
    icon: str
    battle: PeakBattle | None
    boss: bool = False
    maze_id: int | str | None = None

    @property
    def label(self) -> str:
        """Use the provider title or a localized fallback in the render language."""
        if self.boss:
            return tr("Final Boss")
        if self.title:
            return self.title
        return (
            tr("Knight #{id}", id=self.maze_id)
            if self.maze_id is not None
            else tr("Knight")
        )

    @property
    def details(self) -> dict:
        """Return extra SDK battle fields, or an empty mapping for unplayed stages."""
        return (self.battle.model_extra or {}) if self.battle else {}

    @property
    def buff(self) -> dict:
        """Return the selected battle bonus, when available."""
        value = self.details.get("buff")
        return value if isinstance(value, dict) else {}

    @property
    def when(self) -> GameTime | None:
        """Validate the optional challenge time without changing server-local values."""
        if when := self.details.get("challenge_time"):
            try:
                return GameTime.model_validate(when)
            except ValidationError:
                pass
        return None


def encounters(record: AnomalyPeriodRecord) -> list[Encounter]:
    """Pair challenges with enemies by maze ID.

    Args:
        record: Selected Anomaly Arbitration period.

    Returns:
        Boss and Knights in provider order, including unplayed stages.
    """
    extra = record.model_extra or {}
    stages = []

    def played(battle: PeakBattle | None) -> PeakBattle | None:
        if (
            record.has_data
            and battle
            and (battle.model_extra or {}).get("has_challenge_record", True)
        ):
            return battle
        return None

    boss = extra.get("boss_info")
    if not isinstance(boss, dict):
        boss = {}
    if boss or record.boss_record or record.boss_stars:
        stages.append(
            Encounter(
                "",
                boss.get("name_mi18n") or boss.get("name") or "",
                boss.get("icon") or "",
                played(record.boss_record),
                boss=True,
            )
        )
    remaining = list(record.mob_records)
    for info in extra.get("mob_infos") or []:
        if not isinstance(info, dict):
            continue
        key = info.get("maze_id")
        match = next(
            (
                b
                for b in remaining
                if key is not None
                and str((b.model_extra or {}).get("maze_id")) == str(key)
            ),
            None,
        )
        if match:
            remaining.remove(match)
        stages.append(
            Encounter(
                info.get("name") or "",
                info.get("monster_name") or "",
                info.get("monster_icon") or "",
                played(match),
            )
        )
    for battle in remaining:
        key = (battle.model_extra or {}).get("maze_id")
        stages.append(
            Encounter(
                "",
                "",
                "",
                played(battle),
                maze_id=key,
            )
        )
    return stages


def entries(lineup: Lineup, key: str) -> list[dict]:
    """Extract dictionary entries from a supplementary Currency Wars list.

    Args:
        lineup: The selected archive's lineup.
        key: Name of the list retained in the SDK's extra fields.

    Returns:
        Matching entries in provider order.
    """
    return [e for e in (lineup.model_extra or {}).get(key) or [] if isinstance(e, dict)]


CHOICE_GROUPS = (
    ("trait_list", "Bonds"),
    ("spot_light_list", "Plot Armor"),
    ("portal_list", "Investment Environment"),
    ("augment_list", "Investment Strategy"),
)


@dataclass(frozen=True)
class Damage:
    """One damage contribution from a role or bond."""

    name: str
    icon: str
    amount: Decimal
    bond: bool


def damage_rows(lineup: Lineup) -> list[Damage]:
    """Resolve damage by contributor type and run-specific ID.

    Args:
        lineup: The selected archive's lineup with its damage list.

    Returns:
        Finite, nonnegative damage contributions in descending order.
    """
    # Role and bond IDs can overlap. Base character IDs do not identify run roles.
    roles: dict[str, tuple[str | None, str | None]] = {
        str(r.id): (r.name, r.icon) for r in (*lineup.front_roles, *lineup.back_roles)
    }
    bonds = {
        str(t["trait_id"]): (t.get("trait_name"), t.get("icon"))
        for t in entries(lineup, "trait_list")
        if "trait_id" in t
    }
    sources: dict[str, dict[str, tuple[str | None, str | None]]] = {
        "DamageTypeRole": roles,
        "DamageTypeTrait": bonds,
    }
    rows = []
    for hit in entries(lineup, "damage_list"):
        try:
            amount = Decimal(str(hit.get("damage")))
        except InvalidOperation:
            continue
        if not amount.is_finite() or amount < 0:
            continue
        key = str(hit.get("id", ""))
        kind = str(hit.get("damage_type", ""))
        name, icon = sources.get(kind, {}).get(key, (None, None))
        rows.append(
            Damage(
                name or tr("Unknown #{id}", id=key),
                icon or "",
                amount,
                kind == "DamageTypeTrait",
            )
        )
    return sorted(rows, key=lambda row: row.amount, reverse=True)
