using AddOnsMenuEntry;
using ChaosGate;

namespace StreamerMode;

// Saved to data\pluginConfigs\StreamerMode\config.json.
public sealed class Config
{
    public bool StreamerMode { get; set; } = false;
    public bool HideNames { get; set; } = true;
    public bool ShowFriends { get; set; } = false;
    public bool HideChat { get; set; } = true;
    public bool OnlyPartyChat { get; set; } = false;                 // HideChat goes before it
    public bool HidePointer { get; set; } = true;
}

// Hides other players' names, the chat, and the mouse pointer while a controller is used, on this screen. The switches are in the plugin's settings, and on the page of AddOns Menu if that is installed.
public sealed unsafe class Plugin : IChaosPlugin
{
    private const string Failed = "Streamer Mode is NOT working: names and chat stay visible. If the game was just updated, the addon needs an update too.";

    private PluginContext _ctx = null!;
    private Config _config = new();
    private readonly Streamer _streamer = new();
    private readonly SharedNames _shared = new();
    private MousePointer? _pointer;
    private AddOnsEntry? _entry;
    private bool _tried;

    public bool HasSettings => true;

    public void Initialize(PluginContext context)
    {
        _ctx = context;
        _config = _ctx.LoadConfig<Config>() ?? new Config();
        _entry = new AddOnsEntry("StreamerMode", "Streamer Mode", Options, Change);
        _pointer = new MousePointer(_ctx);
        _ctx.Update += OnUpdate;
    }

    public void Dispose()
    {
        _ctx.Update -= OnUpdate;
        _entry?.Dispose();
        _pointer?.Dispose();
        _shared.Clear();
        _streamer.Dispose();
    }

    private string[] Options() => !_streamer.Added
        ? ["Streamer Mode\tNot working\tThe addon needs an update for this game version."]
        :
        [
            $"Streamer Mode\t{AddOnsEntry.OnOff(_config.StreamerMode)}\tHides what is chosen below, on your screen only.",
            $"Hide player names\t{AddOnsEntry.OnOff(_config.HideNames)}\tStars instead of names. Your own name stays.",
            $"Show friends' names\t{AddOnsEntry.OnOff(_config.ShowFriends)}\tOnly your friends' names stay readable.",
            $"Chat\t{ChatNames[(int)Chat]}\t{ChatNotes[(int)Chat]}",
            $"Hide mouse pointer\t{AddOnsEntry.OnOff(_config.HidePointer)}\tWhile you use a controller. Move it to see it.",
        ];

    private static readonly string[] ChatNames = ["Shown", "Hidden", "Party only"];
    private static readonly string[] ChatNotes =
    [
        "The chat box and speech bubbles are as always.",
        "No chat box or speech bubbles. You can still type.",
        "Area, world and tells are hidden, bubbles too.",
    ];

    private Chat Chat
    {
        get => _config.HideChat ? Chat.Hidden : _config.OnlyPartyChat ? Chat.PartyOnly : Chat.Shown;
        set => (_config.HideChat, _config.OnlyPartyChat) = (value == Chat.Hidden, value == Chat.PartyOnly);
    }

    // On the page: shown, party only, hidden
    private static Chat Next(Chat chat, int step) => (chat, step < 0) switch
    {
        (Chat.Shown, false) or (Chat.Hidden, true) => Chat.PartyOnly,
        (Chat.PartyOnly, false) or (Chat.Shown, true) => Chat.Hidden,
        _ => Chat.Shown,
    };

    private void Change(int row, int step)
    {
        if (!_streamer.Added) return;
        if (row == 0) _config.StreamerMode = !_config.StreamerMode;
        else if (row == 1) _config.HideNames = !_config.HideNames;
        else if (row == 2) _config.ShowFriends = !_config.ShowFriends;
        else if (row == 3) Chat = Next(Chat, step);
        else if (row == 4) _config.HidePointer = !_config.HidePointer;
        Apply();
        _ctx.SaveConfig(_config);
    }

    private void Apply()
    {
        var on = _streamer.Added && _config.StreamerMode;
        _streamer.Hide(on && _config.HideNames, on ? Chat : Chat.Shown, _config.ShowFriends);
    }

    private void OnUpdate()
    {
        if (_streamer.Added && _config.StreamerMode && _config.HideNames) _shared.Update(_streamer.Notes, _ctx.Game.Time);
        else _shared.Clear();
        _pointer!.Update(_streamer.Added && _config.StreamerMode && _config.HidePointer);
        if (_tried || !_ctx.Memory.Available) return;
        _tried = true;
        _ctx.Log.Info(_streamer.Add(_ctx.Memory));
        Apply();
        if (!_streamer.Added) _ctx.Notify("Streamer Mode", Failed, NotifyKind.Error);
    }

    public void Draw() { }

    public void DrawSettings()
    {
        if (!_streamer.Added)
        {
            Ui.TextWrapped(_tried ? Failed : "Waiting for the game...");
            return;
        }
        Box(0, "Streamer Mode", _config.StreamerMode);
        Box(1, "Hide other players' names", _config.HideNames);
        Box(2, "Show friends' names", _config.ShowFriends);
        Ui.Text("Chat:");
        foreach (var c in (Chat[])[Chat.Shown, Chat.PartyOnly, Chat.Hidden])
        {
            Ui.SameLine();
            if (!Ui.RadioButton(ChatNames[(int)c], c == Chat) || c == Chat) continue;
            Chat = c;
            Apply();
            _ctx.SaveConfig(_config);
        }
        Box(4, "Hide the mouse pointer while you use a controller", _config.HidePointer);
        Ui.TextWrapped("Only your own screen changes. Names are known from the players near you, your party, friends, requests and chat. Other names, such as the authors of old board posts, can still show.");
    }

    private void Box(int row, string label, bool on)
    {
        if (Ui.Checkbox(label, ref on)) Change(row, 1);
    }
}
