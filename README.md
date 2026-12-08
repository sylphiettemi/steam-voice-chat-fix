# Steam voice chat fix

Unofficial workaround for Steam voice chat that stays on "Connecting" on Windows.

Steam's server assigns you a voice relay. If that relay never answers, the Steam client waits about 60 seconds and gives up. This script patches the client so it asks for a new relay after 4 to 6 seconds.

It does not repair dead relays and cannot choose a relay for you. If Steam only offers relays that do not answer, voice chat will still fail.

> This modifies a file of the Steam client. It is not made or endorsed by Valve. Use it at your own risk.

## Does this match your problem?

- Friends or group voice chat hangs on "Connecting", but leaving and joining again sometimes works.
- In-game voice works.

If it never connects, however often you retry, the cause may be your firewall, network or microphone, and this will probably not help.

## Use

You need [Python 3](https://www.python.org/downloads/). Download `steam_voice_patch.py`, open PowerShell in that folder and run:

```powershell
python steam_voice_patch.py apply "C:\Program Files (x86)\Steam\steamui"
```

Then exit Steam completely and start it again. Change the path if Steam is installed somewhere else.

When you join a voice chat, wait 15 to 20 seconds instead of leaving and joining again.

| Command | What it does |
|---|---|
| `status "<steamui folder>"` | Shows whether the file is original, v1 or v2 |
| `apply "<steamui folder>"` | Applies v2 |
| `apply "<steamui folder>" v1` | Applies the simpler v1 |
| `restore "<steamui folder>"` | Puts the original file back |

Restart Steam after `apply` and `restore`. A Steam update can remove the patch. Run `apply` again if that happens.

## What it changes

The script edits one JavaScript file in `steamui`. It saves the original next to it as `.voicebak` and keeps the file size the same. If it does not recognise the code of your Steam version, it stops without changing anything.

| | Steam | v1 | v2 |
|---|---|---|---|
| Asks for a new relay when there is no answer | No | After about 10 s | After 4 to 6 s |
| Works for group chats and calls you place | - | Yes | Yes |
| Works for calls you accept | - | No | Yes |
| Skips relays that did not answer | - | No | For 10 minutes |

Both versions also fix the retry of an outgoing one-on-one call. `BackOffAndRetryInitiateVoiceChat` reads `m_bInitiatedOneOnOneCall` after `EndVoiceChatInternal` has cleared it, so the retry tries to accept a call instead of placing it again.

To make room, the script shortens some of Steam's voice log messages.

## Tested with

Windows 11, Steam beta build `1796257707`, in real calls. Other versions are untested. Retry timing was checked in a simulation that runs Steam's voice chat code against a fake server.

## Still not connecting?

Open an issue with your Steam build number and the voice log lines that contain `relay` or `Retrying`. You can copy the voice log from the advanced section of Steam's voice settings. Remove your IP address and Steam ID first.

## Related reports

- [steam-for-linux #13904](https://github.com/ValveSoftware/steam-for-linux/issues/13904)
- [Steam forum: voice chat stuck connecting to an unresponsive relay](https://steamcommunity.com/groups/SteamClientBeta/discussions/0/572675720491572436/)

## License

[MIT](LICENSE). This repository contains no Steam files.
