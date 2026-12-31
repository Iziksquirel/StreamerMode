# Streamer Mode

A [ChaosGate](https://github.com/dotChaosGate/ChaosGate) plugin for .hack//Epitaph. It hides other players' names, the chat and the mouse pointer while you stream. Only your own screen changes, and it is off until you turn it on.

- **Hide player names:** stars instead of other players' names, in the game's own text and in the chat box. Your own name stays.
- **Show friends' names:** friends stay readable while everyone else is hidden.
- **Chat:** *Shown*, *Party only* or *Hidden*.
  - *Party only* leaves only party messages in the chat box and in speech bubbles. Area, world and tell messages are hidden, your own ones too. They come back when you switch it off. The game's own notices stay on their own tab. The game itself has no bubbles for party chat; [Party Chat Bubbles](https://github.com/Iziksquirel/PartyBubbles) adds them.
  - *Hidden* hides the chat box and speech bubbles. The chat box is there while you type.
- **Hide mouse pointer:** no mouse pointer over the game while you use a controller. Move the mouse to get it back.

The switches are in the plugin's settings. With [AddOns Menu](https://github.com/Iziksquirel/AddOnsMenu) they are also in the game, under **AddOns > Streamer Mode**.

## What it does not hide

- **Names it doesn't know.** It knows the players near you, your party, friends, open requests and whoever is in the chat log. Nicknames, authors of board posts and other players mentioned in a message can still show.
- **Names drawn by Custom HUD before 0.18.6**, such as on its party plates.

A name that is also a normal word is hidden wherever that word shows. If nothing may slip through on a stream, set Chat to Hidden and check your screen first.

## How it works

- **Names:** the game has two functions that turn a text into letters on the screen. Both get a copy of the text with stars in place of the names in the game's own lists. The game's texts themselves are not changed.
- **Custom HUD:** [Custom HUD](https://github.com/dotChaosGate/CustomHud) draws plates and menus itself. While names are hidden, the plugin shares two lists as `ChaosGate.HiddenNames` with `AppDomain.CurrentDomain.SetData`: a `string[][]` with the names to hide and the names that may show (your own, and friends if you allow it). It is a new array after each change, and null when names are not hidden. Custom HUD and other plugins can read it. The lists stay in the game's memory.
- **Chat:** the chat box, the chat log and new speech bubbles are skipped when they would be drawn. With *Party only*, the game's own check of which messages belong on the open chat tab also leaves out the ones that aren't party chat. The chat log itself is not changed.
- **Mouse pointer:** when a controller is used (read from Windows, or from the game's own buttons for controllers that Windows doesn't report as XInput), the plugin answers the window's question for its pointer with "none", and one more instruction is replaced so that the game doesn't set its own in every frame. It only notes that a key is down, not which text is typed.
- Nothing is sent or saved except the switches, nothing is automated, and no login data or server address is read.

Instructions are replaced with `GameMemory.PatchCode` by jumps to blocks written with `GameMemory.WriteCodeCave`. Turning the plugin off restores all of them. No game files are changed.

- [`streamer.c`](dev/streamer.c) and [`entry.s`](dev/entry.s) are the source of the machine code in `Code.cs`. [`build.py`](dev/build.py) builds it with GCC.
- [`test_streamer.py`](dev/test_streamer.py) runs the game's own functions with it in an emulator.

Made for client 0.1.825a as updated on December 31, 2026. It is added only if the game code it relies on is exactly as in that version. After a game update it does nothing until it is updated, and a message warns you that names and chat are visible.

Tested in game and in the emulator.

## Build

With the .NET 8 SDK, against a ChaosGate checkout or an install:

```
dotnet build StreamerMode -c Release -p:ChaosGateRepo=<full path to a ChaosGate checkout>
dotnet build StreamerMode -c Release -p:ChaosGateFramework=<ChaosGate install>\framework
```

Written with AI (Claude).

## License

[MIT](LICENSE)
