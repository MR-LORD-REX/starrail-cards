# Card gallery

These 26 JPEGs show the output of all 16 card methods. Select a title for its Python example or open an image at full resolution. Each file is smaller than 1 MiB.

The examples use real game data. The renderer hides or replaces the player's name and UID, removes Enka profile text and birthday information, and keeps the game statistics. The images reflect the moment each record was fetched.

## Character builds

Landscape favors a wide display. Portrait keeps the equipment readable at chat width. A benchmark replaces the trace tree with a team and score.

<div class="gallery" markdown="1">

[**Enka character**](../clients/enka/character_card.md) · Landscape  
[![Landscape build with Light Cone, trace tree, stats and relics](enka-character.jpg){ loading=lazy }](enka-character.jpg)

[**Owner character**](../clients/hoyolab/character_card.md) · Landscape  
[![Landscape owner build with preferred stats and traces](hoyolab-character.jpg){ loading=lazy }](hoyolab-character.jpg)

[**Enka character**](../clients/enka/character_card.md) · Portrait  
[![Portrait layout with stats and relics](enka-character-portrait.jpg){ loading=lazy }](enka-character-portrait.jpg)

[**Owner character**](../clients/hoyolab/character_card.md) · Portrait  
[![Portrait owner build with preferred stats and relic rolls](hoyolab-character-portrait.jpg){ loading=lazy }](hoyolab-character-portrait.jpg)

</div>

### Scored builds

<div class="gallery" markdown="1">

[**Enka character**](../clients/enka/character_card.md) · Landscape with benchmark  
[![Landscape optimizer score, team and damage distribution](enka-character-benchmark.jpg){ loading=lazy }](enka-character-benchmark.jpg)

[**Owner character**](../clients/hoyolab/character_card.md) · Landscape with benchmark  
[![Landscape optimizer comparison with team lineup](hoyolab-character-benchmark.jpg){ loading=lazy }](hoyolab-character-benchmark.jpg)

[**Enka character**](../clients/enka/character_card.md) · Portrait with benchmark  
[![Portrait optimizer panel with team and equipment ratings](enka-character-portrait-benchmark.jpg){ loading=lazy }](enka-character-portrait-benchmark.jpg)

[**Owner character**](../clients/hoyolab/character_card.md) · Portrait with benchmark  
[![Portrait team benchmark and relic scores](hoyolab-character-portrait-benchmark.jpg){ loading=lazy }](hoyolab-character-portrait-benchmark.jpg)

</div>

## Profiles and account overview

<div class="gallery" markdown="1">

[**Enka showcase**](../clients/enka/profile_card.md)  
[![Featured characters and account statistics on the public showcase](enka-profile.jpg){ loading=lazy }](enka-profile.jpg)

[**Owner roster**](../clients/hoyolab/profile_card.md)  
[![First roster page with eight builds and position in the full roster](hoyolab-profile.jpg){ loading=lazy }](hoyolab-profile.jpg)

[**Account overview**](../clients/hoyolab/info_card.md)  
[![Account totals and availability of each challenge record](hoyolab-info.jpg){ loading=lazy }](hoyolab-info.jpg)

</div>

## Calendars

The public and personal variants use the same response. Only the personal calendar shows account progress.

<div class="gallery" markdown="1">

[**Event calendar**](../clients/hoyolab/events_card.md) · Public view  
[![Event windows and rewards without progress](hoyolab-events.jpg){ loading=lazy }](hoyolab-events.jpg)

[**Event calendar**](../clients/hoyolab/events_card.md) · Personal view  
[![Personal event calendar with reward counters and progress bars](hoyolab-events-personal.jpg){ loading=lazy }](hoyolab-events-personal.jpg)

[**Endgame schedule**](../clients/hoyolab/endgame_card.md) · Public view  
[![Upcoming and ongoing endgame rotations with available rewards](hoyolab-endgame.jpg){ loading=lazy }](hoyolab-endgame.jpg)

[**Endgame schedule**](../clients/hoyolab/endgame_card.md) · Personal view  
[![Personal schedule with stars and completion status](hoyolab-endgame-personal.jpg){ loading=lazy }](hoyolab-endgame-personal.jpg)

[**Warp schedule**](../clients/hoyolab/banners_card.md)  
[![Character and Light Cone banners grouped by time window](hoyolab-banners.jpg){ loading=lazy }](hoyolab-banners.jpg)

</div>

## Battle records

<div class="gallery" markdown="1">

[**Memory of Chaos**](../clients/hoyolab/moc_card.md)  
[![Memory of Chaos floor results with teams and cycle counts](hoyolab-moc.jpg){ loading=lazy }](hoyolab-moc.jpg)

[**Pure Fiction**](../clients/hoyolab/pf_card.md)  
[![Pure Fiction scores, node buffs and team lineups](hoyolab-pf.jpg){ loading=lazy }](hoyolab-pf.jpg)

[**Apocalyptic Shadow**](../clients/hoyolab/shadow_card.md) · Previous period  
[![Previous rotation with boss portraits and three-node scores](hoyolab-shadow-previous.jpg){ loading=lazy }](hoyolab-shadow-previous.jpg)

[**Currency Wars**](../clients/hoyolab/cw_card.md)  
[![Currency Wars lineup, damage totals, bonds and bonuses](hoyolab-cw.jpg){ loading=lazy }](hoyolab-cw.jpg)

[**Anomaly Arbitration**](../clients/hoyolab/anomaly_card.md)  
[![Anomaly Arbitration knights and final boss with challenge results](hoyolab-anomaly.jpg){ loading=lazy }](hoyolab-anomaly.jpg)

[**Apocalyptic Shadow**](../clients/hoyolab/shadow_card.md) · Current period  
[![Current rotation with bosses and no battles recorded](hoyolab-shadow.jpg){ loading=lazy }](hoyolab-shadow.jpg)

</div>

## Owner progress

<div class="gallery" markdown="1">

[**Real-time notes**](../clients/hoyolab/notes_card.md)  
[![Daily counters with regular and reserved Trailblaze Power](hoyolab-notes.jpg){ loading=lazy }](hoyolab-notes.jpg)

[**Achievements**](../clients/hoyolab/achievements_card.md)  
[![Medal counts and completion bars for each achievement series](hoyolab-achievements.jpg){ loading=lazy }](hoyolab-achievements.jpg)

[**Exploration**](../clients/hoyolab/exploration_card.md) · Overview  
[![World overview with unlocked treasures and completed maps](hoyolab-exploration.jpg){ loading=lazy }](hoyolab-exploration.jpg)

[**Exploration**](../clients/hoyolab/exploration_card.md) · One world  
[![Detailed treasure counts for completed and unfinished maps in one world](hoyolab-exploration-world.jpg){ loading=lazy }](hoyolab-exploration-world.jpg)

</div>

## Regenerate the gallery

Run these commands from the repository root after [configuring the owner's account](../getting-started/accounts.md). The script needs a visible Enka showcase, an accessible HoYoLAB roster and at least one exploration world. It selects featured characters that also appear in the roster.

```sh
pip install "starrail-cards[docs]"
python main.py
python -m mkdocs build --strict
```

- `HOYO_LTOKEN_V2`, `HOYO_LTUID_V2` and `HSR_GAME_UID` select the owner. Set all three optional variables `TOKEN_2`, `LTUID_2` and `UID_2` together to use a separate general account. Otherwise the owner serves both roles.
- Live scoring sends a selected build from each provider to the [optimizer](../guides/scoring.md). The SDK removes player identity. To leave the four scored files untouched and skip scoring, use `python main.py --skip-benchmarks`.
- The script stages the full set before updating the JPEGs in `docs/examples`. It preserves full image dimensions and lowers JPEG quality when necessary. A failed provider request leaves the previous gallery intact.
- Review the [privacy guide](../guides/privacy.md) before sharing the files. The personal examples still reveal progress, loadouts and activity. Building the documentation copies the examples to the local `site` directory.
