using System.Buffers.Binary;
using System.Runtime.InteropServices;
using ChaosGate;

namespace StreamerMode;

/// <summary>What shows of the chat, as in dev/entry.s.</summary>
internal enum Chat { Shown, Hidden, PartyOnly }

/// <summary>
/// Everything that touches the game (dev/streamer.c). It is only put in when all the game code that it relies on looks exactly as in
/// client 0.1.825a. Only what this screen shows is changed. Nothing is sent, and no name or message is altered in the game's own data.
/// </summary>
internal sealed unsafe class Streamer : IDisposable
{
    private const string ListSig = "55 41 57 41 56 41 55 41 54 56 57 53 48 81 EC 88 00 00 00 48 8D AC 24 80 00 00 00 48 C7 45 00 FE FF FF FF 44 89 C3 48 89 D7 48 89 CE";
    private const long List = 0x1406C2EA0;           // where that is in 0.1.825a; the other addresses below are too
    private const string NotesKey = "ChaosGate.StreamerMode.Notes";

    // The notes, as in dev/streamer.c
    private const int Names = 0, ChatNote = 4, Known = 8, First = 0x48, NotesSize = 0x248 + 1025 * 64 + 0x10000 + 0x2000;

    // The table at the end of the block: 0 = the notes, else a game address
    private static readonly long[] StreamerTable = [0, 0x1406379C0, 0x1406B4665, 0x1406F2B7D, 0x1406F2B9B, 0x1406F5BA0, 0x1406D85B1, 0x1406D85DC, 0x1407E9A2B,
        0x1407914A5, 0x1407B4EC5, 0x1407B5016, 0x1407B51E6, 0x140796DA1, 0x140796E47, 0x140797C38, 0x140797C80, 0x1406F5BD2];

    // Which part goes where, in the order they are put in
    private static readonly (int Part, long At)[] StreamerPlaces = [(1, 0x1406B4660), (0, 0x14063C9F3), (5, 0x1407E9A03), (2, 0x1406F2B78), (3, 0x1406F5B9B), (4, 0x1406D85AA),
        (6, 0x1407914A0), (7, 0x1407B4EC0), (8, 0x1407B5010), (9, 0x1407B51E0), (10, 0x140796D9B), (11, 0x140797C32)];

    private readonly List<CodePatch> _patches = new();
    private byte* _notes;

    public bool Added => _patches.Count == StreamerPlaces.Length;

    /// <summary>What the block has noted; null before it is there.</summary>
    public byte* Notes => _notes;

    /// <summary>Puts it in; returns what happened, for the log.</summary>
    public string Add(GameMemory mem)
    {
        var list = mem.Resolve("streamermode.list", ListSig);
        if (list == 0) return "not found";

        // The notes outlive the plugin, as the block does, since the game may still be in it when the plugin is turned off.
        if (!nint.TryParse(Environment.GetEnvironmentVariable(NotesKey), out var notes) || notes == 0)
        {
            notes = (nint)NativeMemory.AllocZeroed(NotesSize);
            Environment.SetEnvironmentVariable(NotesKey, notes.ToString());
        }
        _notes = (byte*)notes;
        Hide(false, Chat.Shown, false);
        return Put(mem, list);
    }

    private string Put(GameMemory mem, nint list)
    {
        foreach (var (at, want) in Code.StreamerExpected)
        {
            var now = new byte[want.Length];
            if (mem.ReadBytes((nint)(list + at), now) != now.Length || !now.AsSpan().SequenceEqual(want)) return $"different at {at:X}";
        }
        nint Real(long address) => (nint)(list + (address - List));

        var blocks = (byte[])Code.Streamer.Clone();
        int Offset(int i) => BinaryPrimitives.ReadInt32LittleEndian(blocks.AsSpan(i * 4));
        for (var i = 0; i < StreamerTable.Length; i++)
            BinaryPrimitives.WriteInt64LittleEndian(blocks.AsSpan(Offset(StreamerPlaces.Length) + i * 8), StreamerTable[i] == 0 ? (nint)_notes : Real(StreamerTable[i]));
        var cave = mem.WriteCodeCave("streamer-mode", blocks.Length, _ => blocks);
        if (cave == 0) return "no room for the code";

        foreach (var (part, where) in StreamerPlaces)
        {
            var at = Real(where);
            var old = new byte[5];
            if (mem.ReadBytes(at, old) != 5) { Remove(); return "not readable"; }
            var skip = old[0] == 0xE8 ? 1 : 0;                       // a call stays one, and its first byte is not touched
            var jump = new byte[5];
            jump[0] = 0xE9;
            BinaryPrimitives.WriteInt32LittleEndian(jump.AsSpan(1), checked((int)(cave + Offset(part) - (at + 5))));
            var patch = mem.PatchCode(at + skip, old.AsSpan(skip), jump.AsSpan(skip));
            if (patch == null) { Remove(); return $"not changed at {where:X}"; }
            _patches.Add(patch);
        }
        return "added";
    }

    private void Remove()
    {
        for (var i = _patches.Count - 1; i >= 0; i--) _patches[i].Dispose();
        _patches.Clear();
    }

    private int Get(int note) => Volatile.Read(ref *(int*)(_notes + note));
    private void Set(int note, int value) => Volatile.Write(ref *(int*)(_notes + note), value);

    /// <summary>What Streamer Mode hides: names, but not those of friends if they may show, and the chat, or all of it but party chat.</summary>
    public void Hide(bool names, Chat chat, bool friends)
    {
        if (_notes == null) return;
        if (names && Get(Names) == 0)                                // forgets who was around the last time
        {
            Set(Known, 0);
            new Span<byte>(_notes + First, 512).Clear();
        }
        Set(Names, !names ? 0 : friends ? 2 : 1);
        Set(ChatNote, (int)chat);
    }

    public void Dispose()
    {
        Remove();
        Hide(false, Chat.Shown, false);
    }
}
