# HoYoLAB accounts

[Enka](../clients/enka/index.md) only needs a public game UID. Every [HoYoLAB](../clients/hoyolab/index.md) client needs a configured general account, even for public records. The SDK uses a cookie pair for authentication and a separate game UID to select a role.

## Configure one account

Use environment variables or a local `.env` in the working directory. Replace the placeholders privately. Keep the file out of version control and logs.

```dotenv
HOYO_LTOKEN_V2=<authentication cookie>
HOYO_LTUID_V2=<HoYoLAB account ID cookie>
HSR_GAME_UID=<9 or 10 digit game UID>
```

`HOYO_LTUID_V2` identifies the HoYoLAB account. `HSR_GAME_UID` is the in-game identifier printed on a profile. Use the game UID with card methods. For account configuration details, see the [SDK authentication guide](https://mr-lord-rex.github.io/hoyo-py/guides/authentication/).

The SDK tries explicit settings, then the process environment, then the selected file. Supply both cookies together in one place. An incomplete pair in the environment raises an error. `env_file=None` disables file lookup and still permits environment variables.

## Choose the right request

| Request | Credentials and target |
| --- | --- |
| Overview or battle | Configure the general account and pass a target `uid`. HoYoLAB controls record visibility. A per-call `private_cookies` override is optional. |
| Calendar | Call without a target for the general account. To use a different role, pass its `private_cookies` and either `uid=` or a `game_uid` on the credentials. |
| Roster, character, notes, achievements or exploration | Pass the owner's `uid` and matching `private_cookies=` on **every call**, including when the owner is the general account. |

HoYoLAB methods accept a keyword-only `server=` override. The SDK infers the region from the game UID when possible. See [supported regions](https://mr-lord-rex.github.io/hoyo-py/games/hsr/regions/).

## Make an owner request

Here one account serves as both the general account and the owner. The example uses `python-dotenv`, installed with `hoyo-py`, to read the same file for the explicit owner argument.

```python
import asyncio
import os
from contextlib import closing

from dotenv import load_dotenv
from hoyo import Credentials
from pydantic import SecretStr

from starrail_cards import HoyolabCards


async def main() -> None:
    load_dotenv(".env")
    uid = os.environ["HSR_GAME_UID"]
    owner = Credentials(
        ltoken_v2=SecretStr(os.environ["HOYO_LTOKEN_V2"]),
        ltuid_v2=SecretStr(os.environ["HOYO_LTUID_V2"]),
        game_uid=uid,
    )
    async with HoyolabCards(cookies=owner, env_file=None) as cards:
        result = await cards.notes_card(uid, private_cookies=owner)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "my-notes.png")


asyncio.run(main())
```

The SDK also accepts a mapping with `ltoken_v2` and `ltuid_v2` keys. A declared `game_uid` provides a local ownership check. HoYoLAB enforces access, and a UID mismatch can raise `UIDMismatchError`.

In a service, keep general credentials on the client and resolve owner credentials separately for each authorized request. Avoid loading individual users' credentials into process-wide environment variables. See [privacy](../guides/privacy.md) and [client reuse](clients.md).
