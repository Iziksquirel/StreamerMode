using System.Runtime.InteropServices;
using ChaosGate;

namespace StreamerMode;

/// <summary>
/// Hides the mouse pointer over the game while a controller is used. Moving or clicking the mouse shows it again.
/// Windows asks the window for its pointer with WM_SETCURSOR; while it is hidden the answer is "none". The game also sets its pointer in every
/// frame, so while it is hidden one byte of the game's code makes it skip that.
/// </summary>
internal sealed class MousePointer : IDisposable
{
    private const uint KillFocus = 0x08, SetCursorMessage = 0x20, KeyDown = 0x100, KeyUp = 0x101, SysKeyDown = 0x104, SysKeyUp = 0x105, MouseMove = 0x200;
    private const int Client = 1;                                    // WM_SETCURSOR: over the game's picture, not over its frame
    private const int Nudge = 4;                                     // pixels; less than this is a bumped desk
    private const long MouseTime = 1000, KeyTime = 250, CheckTime = 250;    // milliseconds

    // Where the game sets its pointer (0x140369F42 in 0.1.825a): test dil, dil; jne past it. Made jmp, it always goes past.
    private const string GameSets = "40 84 FF 75 3D 48 8B 8E F0 1F 00 00 48 83 C1 10 84 C0 74 04 B2 1C EB 02 31 D2 E8 ?? ?? ?? ??";
    private const int Jump = 3;

    // The game's own controller buttons, for controllers that are not XInput. The scene object is the first argument of the game's HUD drawing.
    private const string HudDraw = "55 41 57 41 56 41 55 41 54 56 57 53 48 81 EC 48 04 00 00 48 8D AC 24 80 00 00 00 44 0F 29 BD B0 03 00 00";
    private const int Kind = 0x21060, Buttons = 0x21120;             // from the start of the game's main block: the page shown now, and its buttons
    private const int Town = 28496, Area = 60528;                    // where the HUD of a town (page 11) and of an area (page 12) is in that block

    private readonly PluginContext _ctx;
    private readonly bool[] _keys = new bool[512];
    private long _keyAt = -KeyTime, _mouseAt = -MouseTime, _nextCheck, _nextScan;
    private int _keysDown, _pad = -1, _scanning;
    private volatile bool _on, _hidden, _noPads;
    private Point _hiddenAt, _last;                                  // _last: only for the window thread

    private CodePatch? _skip;
    private nint _gameSets;
    private bool _cannot;

    private RootWatch? _watch;
    private nint _hudDraw;
    private bool _noWatch;
    private ulong _hits;
    private long _nextArm;

    public MousePointer(PluginContext ctx)
    {
        _ctx = ctx;
        ctx.WindowMessage += OnMessage;
    }

    public void Dispose()
    {
        _ctx.WindowMessage -= OnMessage;
        GameSetsAgain();
        Show();
        _watch?.Dispose();
        _watch = null;
    }

    private void Show()
    {
        if (!_hidden) return;
        _hidden = false;
        GameSetsAgain();
        Ask();
    }

    private void GameSetsAgain()
    {
        _skip?.Dispose();
        _skip = null;
    }

    private bool GameSkips()
    {
        if (_skip != null) return true;
        if (_cannot) return false;
        if (!_ctx.Memory.Available) return false;
        if (_gameSets == 0) _gameSets = _ctx.Memory.Resolve("streamermode.pointer", GameSets);
        if (_gameSets != 0) _skip = _ctx.Memory.PatchCode(_gameSets + Jump, [0x75], [0xEB]);
        if (_skip != null) return true;
        _cannot = true;                                              // without it the pointer would only flicker
        _ctx.Log.Info("The mouse pointer can't be hidden in this game version.");
        return false;
    }

    /// <summary>Call it every frame.</summary>
    public void Update(bool on)
    {
        _on = on;
        if (!_hidden) GameSetsAgain();                               // the mouse was used
        if (!on)
        {
            Show();
            return;
        }
        var now = Environment.TickCount64;
        if (_ctx.Game.OverlayMenuOpen)                               // ChaosGate's own window is used with the mouse
        {
            Volatile.Write(ref _mouseAt, now);
            _hidden = false;
            GameSetsAgain();
            return;
        }
        if (_cannot || !_ctx.Game.IsFocused) return;
        if (!_hidden)
        {
            // Both are read each time, so that neither is out of date when the other one stops
            var used = PadUsed(now) | GameButtons(now);
            if (!used || now - Volatile.Read(ref _mouseAt) < MouseTime || !GetCursorPos(out var at) || !GameSkips()) return;
            _hiddenAt = at;
            _hidden = true;
            _nextCheck = 0;
        }
        // Something else can set a pointer again, for example ChaosGate's window when it closes.
        if (now < _nextCheck) return;
        _nextCheck = now + CheckTime;
        var info = new CursorInfo { Size = Marshal.SizeOf<CursorInfo>() };
        if (GetCursorInfo(ref info) && (info.Flags & 1) != 0 && info.Cursor != 0 && OverGame(info.At)) Ask();
    }

    // Makes the window decide about its pointer now, not only when the mouse moves. Its answer is OnMessage below, or the game's own.
    private void Ask()
    {
        var window = _ctx.Game.WindowHandle;
        if (window != 0 && GetCursorPos(out var at) && OverGame(at)) PostMessageW(window, SetCursorMessage, window, Client | (nint)MouseMove << 16);
    }

    private bool OverGame(Point at)
    {
        var window = _ctx.Game.WindowHandle;
        return window != 0 && WindowFromPoint(at) == window && ScreenToClient(window, ref at) && GetClientRect(window, out var r)
            && at.X >= 0 && at.Y >= 0 && at.X < r.Right && at.Y < r.Bottom;
    }

    // On the window's own thread, for every message
    private void OnMessage(WindowMessage m)
    {
        switch (m.Msg)
        {
            case SetCursorMessage:
                if (!_on || !_hidden || (short)m.LParam != Client) return;
                var clicked = (m.LParam >> 16 & 0xFFFF) != MouseMove;
                if (clicked || !GetCursorPos(out var at) || Math.Abs(at.X - _hiddenAt.X) >= Nudge || Math.Abs(at.Y - _hiddenAt.Y) >= Nudge)
                {
                    Volatile.Write(ref _mouseAt, Environment.TickCount64);
                    _hidden = false;                                 // and the game sets its pointer
                    return;
                }
                SetCursor(0);
                m.Handled = true;
                m.Result = 1;
                return;
            case MouseMove when !_hidden:
                if (GetCursorPos(out var now) && (now.X != _last.X || now.Y != _last.Y))     // Windows also sends it without a move
                {
                    _last = now;
                    Volatile.Write(ref _mouseAt, Environment.TickCount64);
                }
                return;
            case KeyDown or SysKeyDown or KeyUp or SysKeyUp:
                var key = (int)(m.LParam >> 16) & 0x1FF;
                var down = m.Msg is KeyDown or SysKeyDown;
                if (_keys[key] != down)
                {
                    _keys[key] = down;
                    Volatile.Write(ref _keysDown, _keysDown + (down ? 1 : -1));
                }
                Volatile.Write(ref _keyAt, Environment.TickCount64);
                return;
            case KillFocus:
                Array.Clear(_keys);
                Volatile.Write(ref _keysDown, 0);
                return;
        }
    }

    // Any XInput controller: a button, or a trigger or stick moved well out of its middle
    private bool PadUsed(long now)
    {
        if (_noPads) return false;
        try
        {
            if (_pad >= 0)
            {
                if (XInputGetState((uint)_pad, out var s) == 0) return Used(s);
                _pad = -1;
            }
            // Asking for a controller that is not there is slow, so that is done seldom and not here.
            if (now >= _nextScan && Interlocked.CompareExchange(ref _scanning, 1, 0) == 0)
            {
                _nextScan = now + 2000;
                Task.Run(Scan);
            }
        }
        catch (Exception ex) when (ex is DllNotFoundException or EntryPointNotFoundException) { _noPads = true; }
        return false;
    }

    private void Scan()
    {
        try
        {
            var found = -1;
            for (var i = 0; i < 4; i++)                              // the one that is being used, else the first
                if (XInputGetState((uint)i, out var s) == 0 && (found < 0 || Used(s))) found = i;
            _pad = found;
        }
        catch (Exception) { _noPads = true; }
        finally { Volatile.Write(ref _scanning, 0); }
    }

    private static bool Used(Pad s) => s.Buttons != 0 || s.LeftTrigger > 64 || s.RightTrigger > 64 || Far(s.LeftX) || Far(s.LeftY) || Far(s.RightX) || Far(s.RightY);
    private static bool Far(short stick) => stick is > 12000 or < -12000;

    // The game's buttons can also come from the keyboard, so they don't count while a key is down or just was.
    private bool GameButtons(long now)
    {
        if (_watch == null)
        {
            Arm(now);
            return false;
        }
        if (!_watch.Latest(out var args, out var hits) || hits == _hits) return false;
        _hits = hits;
        if (Volatile.Read(ref _keysDown) > 0 || now - Volatile.Read(ref _keyAt) < KeyTime) return false;
        // Chaos KBM shares when it last turned a key or mouse button into a controller button
        if (AppDomain.CurrentDomain.GetData("ChaosGate.KeysUsed") is long[] { Length: 1 } used && now - Volatile.Read(ref used[0]) < KeyTime) return false;
        var hud = (nint)args.Arg1;
        foreach (var (page, at) in new[] { (11, Town), (12, Area) })
            if (_ctx.Memory.Read<byte>(hud - at + Kind, out var kind) && kind == page) return _ctx.Memory.Read<uint>(hud - at + Buttons, out var buttons) && buttons != 0;
        return false;
    }

    private void Arm(long now)
    {
        if (_noWatch || now < _nextArm || !_ctx.Memory.Available) return;
        _nextArm = now + 5000;
        if (_hudDraw == 0) _hudDraw = _ctx.Memory.Resolve("streamermode.huddraw", HudDraw);
        if (_hudDraw == 0)
        {
            _noWatch = true;                                         // XInput controllers still count
            return;
        }
        for (var slot = 3; slot >= 0; slot--)
        {
            _watch = _ctx.Memory.ArmRoot(slot, _hudDraw, out var why);
            if (_watch != null) return;
            if (why == RootArmFailure.SlotBusy) continue;
            _noWatch = why.IsPermanent();
            return;
        }
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct Point { public int X, Y; }

    [StructLayout(LayoutKind.Sequential)]
    private struct Rect { public int Left, Top, Right, Bottom; }

    [StructLayout(LayoutKind.Sequential)]
    private struct CursorInfo { public int Size, Flags; public nint Cursor; public Point At; }

    [StructLayout(LayoutKind.Sequential)]
    private struct Pad { public uint Packet; public ushort Buttons; public byte LeftTrigger, RightTrigger; public short LeftX, LeftY, RightX, RightY; }

    [DllImport("user32.dll")] private static extern bool GetCursorPos(out Point at);
    [DllImport("user32.dll")] private static extern bool GetCursorInfo(ref CursorInfo info);
    [DllImport("user32.dll")] private static extern nint SetCursor(nint cursor);
    [DllImport("user32.dll")] private static extern nint WindowFromPoint(Point at);
    [DllImport("user32.dll")] private static extern bool ScreenToClient(nint window, ref Point at);
    [DllImport("user32.dll")] private static extern bool GetClientRect(nint window, out Rect r);
    [DllImport("user32.dll")] private static extern bool PostMessageW(nint window, uint message, nint wparam, nint lparam);
    [DllImport("xinput1_4.dll")] private static extern uint XInputGetState(uint index, out Pad state);
}
