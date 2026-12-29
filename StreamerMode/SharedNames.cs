using System.Text;

namespace StreamerMode;

/// <summary>
/// Shares the names with Custom HUD and other plugins that draw names themselves:
/// "ChaosGate.HiddenNames" = string[][] { names to hide, names that may show }. A new array after each change, null when names are not hidden.
/// </summary>
internal sealed unsafe class SharedNames
{
    public const string Key = "ChaosGate.HiddenNames";

    // The notes, as in dev/streamer.c
    private const int Count = 8, OwnLength = 12, Own = 16, OwnSize = 56, List = 0x248, Entry = 64, Most = 1024;
    private const int Length = 2, Who = 3, Text = 4, Longest = 60, Short = 0x80, Friend = 1;

    // The game's threads clear every "who" and fill it again each frame, so for this long one that is missing doesn't end a friendship.
    private const double Patience = 1;

    private readonly byte[] _seen = new byte[(Most + 1) * Entry];    // each entry as it was shared: length, may show, text
    private readonly double[] _friendAt = new double[Most + 1];
    private readonly byte[] _own = new byte[OwnSize];
    private int _count, _ownLength;
    private string[][]? _shared;                                    // null = nothing is shared

    public void Clear()
    {
        if (_shared != null && ReferenceEquals(AppDomain.CurrentDomain.GetData(Key), _shared)) AppDomain.CurrentDomain.SetData(Key, null);
        _shared = null;
    }

    /// <summary>Call it every frame while names are hidden.</summary>
    public void Update(byte* notes, double now)
    {
        var changed = _shared == null;
        if (changed)
        {
            _count = _ownLength = 0;
            Array.Clear(_seen);
            Array.Fill(_friendAt, double.NegativeInfinity);
        }

        // 0 is also what the game's thread sets before it copies the name
        var length = *(int*)(notes + OwnLength);
        if (length is > 0 and <= OwnSize)
        {
            var own = new ReadOnlySpan<byte>(notes + Own, length);
            if (length != _ownLength || !own.SequenceEqual(_own.AsSpan(0, length)))
            {
                own.CopyTo(_own);
                _ownLength = length;
                changed = true;
            }
        }

        var count = Math.Clamp(*(int*)(notes + Count), 0, Most);
        changed |= count != _count;
        _count = count;
        Span<byte> entry = stackalloc byte[Entry];
        for (var i = 1; i <= count; i++)
        {
            new ReadOnlySpan<byte>(notes + List + i * Entry, Entry).CopyTo(entry);
            var seen = _seen.AsSpan(i * Entry, Entry);
            var size = entry[Length] is > 0 and <= Longest ? entry[Length] : 0;   // the short forms are for the game's chat box only
            var name = entry.Slice(Text, size);
            var same = seen[0] == size && seen.Slice(Text, size).SequenceEqual(name);
            if (entry[Who] == Friend) _friendAt[i] = now;
            else if (entry[Who] != 0 || !same) _friendAt[i] = double.NegativeInfinity;
            var show = (byte)(now - _friendAt[i] <= Patience ? 1 : 0);
            if (same && seen[1] == show) continue;
            seen[0] = (byte)size;
            seen[1] = show;
            name.CopyTo(seen[Text..]);
            changed = true;
        }
        if (!changed) return;

        var hide = new HashSet<string>();
        var may = new HashSet<string>();
        for (var i = 1; i <= count; i++)
            if (_seen[i * Entry] is var size and > 0)
                (_seen[i * Entry + 1] != 0 ? may : hide).Add(Encoding.UTF8.GetString(_seen, i * Entry + Text, size));
        if (_ownLength > 0) may.Add(Encoding.UTF8.GetString(_own, 0, _ownLength));
        hide.ExceptWith(may);                                                     // the party's list has the player too
        AppDomain.CurrentDomain.SetData(Key, _shared = [hide.ToArray(), may.ToArray()]);
    }
}
