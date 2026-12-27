# Streamer Mode

A [ChaosGate](https://github.com/dotChaosGate/ChaosGate) plugin for .hack//Epitaph. It hides other players' names and the chat while you stream. Only your own screen changes, and it is off until you turn it on.

- **Hide player names:** stars instead of other players' names, in the game's own text and in the chat box. Your own name stays.
- **Show friends' names:** friends stay readable while everyone else is hidden.
- **Hide chat:** hides the chat box and speech bubbles. The chat box is there while you type.

The switches are in the plugin's settings. With [AddOns Menu](https://github.com/Iziksquirel/AddOnsMenu) they are also in the game, under **AddOns > Streamer Mode**.

## What it does not hide

- **Names it doesn't know.** It knows the players near you, your party, friends, open requests and whoever is in the chat log. Nicknames, authors of board posts and other players mentioned in a message can still show.
- **Names drawn by Custom HUD**, such as its party plates.

A name that is also a normal word is hidden wherever that word shows. If nothing may slip through on a stream, turn on Hide chat and check your screen first.

## How it works

- **Names:** the game has two functions that turn a text into letters on the screen. Both get a copy of the text with stars in place of the names in the game's own lists. The game's texts themselves are not changed.
- **Chat:** the chat box, the chat log and new speech bubbles are skipped when they would be drawn.
- Nothing is sent or saved except the switches, nothing is automated, and no login data or server address is read.

Instructions are replaced with `GameMemory.PatchCode` by jumps to blocks written with `GameMemory.WriteCodeCave`. Turning the plugin off restores all of them. No game files are changed.

- [`streamer.c`](dev/streamer.c) and [`entry.s`](dev/entry.s) are the source of the machine code in `Code.cs`. [`build.py`](dev/build.py) builds it with GCC.
- [`test_streamer.py`](dev/test_streamer.py) runs the game's own functions with it in an emulator.

Made for client 0.1.825a. It is added only if the game code it relies on is exactly as in that version. After a game update it does nothing until it is updated, and a message warns you that names and chat are visible.

Tested in game: names in the chat box. The rest is tested in the emulator only.

## Build

With the .NET 8 SDK, against a ChaosGate checkout or an install:

```
dotnet build StreamerMode -c Release -p:ChaosGateRepo=<full path to a ChaosGate checkout>
dotnet build StreamerMode -c Release -p:ChaosGateFramework=<ChaosGate install>\framework
```

Written with AI (Claude).

## License

[MIT](LICENSE)
