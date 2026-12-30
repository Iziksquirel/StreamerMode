// Streamer Mode: hides other players' names and the chat on this screen only (client 0.1.825a). Built by build.py into one flat block.
// Names: the game has two functions that turn a text into glyphs, one for its usual font (draw_text stands in front of it) and one for the
// small font of the new chat box (small_text). Both get a copy of the text with
// stars in place of each name that the game itself lists: players nearby, party, friends, requests and whoever is in the chat log.
// The texts themselves, what is sent and what is saved stay as they are. All of it runs on the game's own threads.
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long long u64; typedef long long i64;

enum { NAMES = 1024, LONGEST = 60, TEXT = 3000, SHORT = 0x80, FRIEND = 1, OTHER = 2 };
typedef struct { u16 next; u8 len, who, text[LONGEST]; } Name;          // 64 bytes. len has SHORT set for the short form of a name
typedef struct {
    u32 names, chat;                                                    // 0x00 the switches; names: 1 hides all, 2 all but friends; chat: see entry.s
    u32 count, own;                                                     // 0x08 names known, length of the player's own
    u8 me[56];                                                          // 0x10
    u16 first[256];                                                     // 0x48 for each first letter, the first name (from 1)
    Name list[NAMES + 1];                                               // 0x248
    u8 big[0x10000];                                                    // for texts too long for the stack
    u8 small[0x2000];                                                   // for the chat box
} Notes;
typedef struct { const u8 *ptr; i64 len; } Slice;
typedef void (*Layout)(void *, void *, const u8 *, i64, u64, u64, u64, u64, void *, u64);

extern struct { Notes *notes; Layout layout; } T __attribute__((visibility("hidden")));
#define N (T.notes)
#define AT(t, o) (*(t *)(m + (o)))

static int same(const u8 *a, const u8 *b, i64 n)
{
    while (n--) if (a[n] != b[n]) return 0;
    return 1;
}

static void add(const u8 *p, i64 len, int kind, int who)
{
    Notes *n = N;
    if (!p || len < 1 || len > LONGEST) return;
    u16 k = n->first[*p];
    for (; k; k = n->list[k].next) if (n->list[k].len == (len | kind) && same(n->list[k].text, p, len)) { n->list[k].who |= who; return; }
    if (n->count == NAMES) {                                            // starts over; everyone still listed is back within this frame or the next
        n->count = 0;
        for (int i = 0; i < 256; i++) n->first[i] = 0;
    }
    k = (u16)++n->count;
    Name *e = &n->list[k];
    for (i64 i = 0; i < len; i++) e->text[i] = p[i];
    e->len = (u8)(len | kind);
    e->who = (u8)who;
    e->next = n->first[*p];
    n->first[*p] = k;
}

// The chat box has an option for short names: one word of the name, at most 8 letters
static void add_short(const u8 *p, i64 len, int who)
{
    i64 l = 0, letters = 0;
    for (; l < len; l++) if ((p[l] & 0xC0) != 0x80 && ++letters > 8) break;
    add(p, l, SHORT, who);
}

static void add_name(const u8 *p, i64 len, int who)
{
    Notes *n = N;
    if (!p || len < 1 || len > LONGEST) return;
    if (who == OTHER)                                                   // a friend who is also nearby is still a friend
        for (u16 k = n->first[*p]; k; k = n->list[k].next)
            if (n->list[k].len == len && n->list[k].who & FRIEND && same(n->list[k].text, p, len)) return;
    add(p, len, 0, who);
    if (len == n->own && same(n->me, p, len)) return;
    i64 a = 0, b = len;
    while (a < len && p[a] == ' ') a++;
    while (b > a && p[b - 1] == ' ') b--;
    i64 first = a, last = b;
    while (first < b && p[first] != ' ') first++;
    while (last > a && p[last - 1] != ' ') last--;
    if (len > 8 || len == 1 || first < b || a) add_short(p + a, first - a, who);        // else it is the name itself
    if (last > a) add_short(p + last, b - last, who);
}

// Entries of any of the game's lists have the name's pointer at +8 and its length at +10h
static void add_all(const u8 *p, i64 count, i64 size, int who)
{
    if (!p || count < 1 || count > 4096) return;
    for (; count--; p += size) add_name(*(const u8 **)(p + 8), *(i64 *)(p + 16), who);
}

// Before the game draws its menus and windows, and when it looks at the buttons. m = the menu
void collect(u8 *m)
{
    Notes *n = N;
    if (!n->names) return;
    n->own = 0;
    if (AT(i64, 0x2770) != -1 && AT(i64, 0x2780) > 0 && AT(i64, 0x2780) <= (i64)sizeof n->me) {
        for (i64 i = 0; i < AT(i64, 0x2780); i++) n->me[i] = AT(u8 *, 0x2778)[i];
        n->own = (u32)AT(i64, 0x2780);
    }
    for (u32 i = 1; i <= n->count; i++) n->list[i].who = 0;             // friends can change
    add_all(AT(u8 *, 0xCB0), AT(i64, 0xCB8), 0xB0, n->names == 2 ? FRIEND : OTHER);     // friends, before all others
    add_all(AT(u8 *, 0xC80), AT(i64, 0xC88), 0xA8, OTHER);              // players nearby
    add_all(AT(u8 *, 0xCC8), AT(i64, 0xCD0), 0xA8, OTHER);                     // card requests
    add_all(AT(u8 *, 0xCE0), AT(i64, 0xCE8), 0xA8, OTHER);                     // party requests
    if (AT(i64, 0xE58) != -1) add_all(AT(u8 *, 0xE60), AT(i64, 0xE68), 0xA8, OTHER);   // the party
    add_all(AT(u8 *, 0x15A0), AT(i64, 0x15A8), 0x38, OTHER);                   // the party's health bars
    i64 cap = AT(i64, 0x6D8), head = AT(i64, 0x6E8), len = AT(i64, 0x6F0);      // the chat log, a ring
    u8 *log = AT(u8 *, 0x6E0);
    if (log && cap > 0 && len > 0 && len <= cap && head >= 0 && head < cap) {
        i64 top = cap - head < len ? cap - head : len;
        add_all(log + head * 0x48, top, 0x48, OTHER);
        add_all(log, len - top, 0x48, OTHER);
    }
}

static int letter(u8 c) { return (u8)((c | 0x20) - 'a') < 26 || (u8)(c - '0') < 10; }

// Copies the text with stars in place of names. Never longer than the text.
static i64 mask(const u8 *t, i64 len, u8 *out)
{
    Notes *n = N;
    i64 o = 0;
    for (i64 i = 0; i < len;) {
        i64 best = 0;
        int show = 0;
        if (i == 0 || !letter(t[i]) || !letter(t[i - 1]))
            for (u16 k = n->first[t[i]]; k; k = n->list[k].next) {
                const Name *e = &n->list[k];
                i64 l = e->len & ~SHORT, end = i + l;
                if (e->len & SHORT && (i || end >= len || t[end] != ':')) continue;     // only as the chat box writes it
                if (l < best || end > len || !same(e->text, t + i, l)) continue;
                if (end < len && letter(t[end]) && letter(t[end - 1])) continue;        // only the start of a longer word
                if (e->len == 1 && len != 1) continue;                                     // "A" is also a word
                show = (l > best || show) && e->who == FRIEND;                          // two with this name: only if both may
                best = l;
            }
        if (!best) { out[o++] = t[i++]; continue; }
        int mine = show || (best == n->own && same(n->me, t + i, best));
        for (; best--; i++) {
            if (mine) { out[o++] = t[i]; continue; }
            if ((t[i] & 0xC0) == 0x80) continue;
            out[o++] = '*';
            if (t[i] >= 0xE0) out[o++] = '*';                                           // as wide as a Japanese letter
        }
    }
    return o;
}

// The small font. Returns the text to draw and changes its length. Nothing else uses this copy until it is drawn.
const u8 *small_text(const u8 *text, i64 len, i64 *shown)
{
    Notes *n = N;
    *shown = len;
    if (!n->names || !n->count || len < 1) return text;
    if (len > (i64)sizeof n->small) len = sizeof n->small;
    *shown = mask(text, len, n->small);
    return n->small;
}

void draw_text(void *out, void *font, const u8 *text, i64 len, u64 a, u64 b, u64 c, u64 d, void *e, u64 f)
{
    u8 copy[TEXT];
    if (N->names && N->count && len > 0) {
        u8 *to = len <= TEXT ? copy : N->big;
        if (len > (i64)sizeof N->big) len = sizeof N->big;              // no text of the game is that long
        len = mask(text, len, to);
        text = to;
    }
    T.layout(out, font, text, len, a, b, c, d, e, f);
}
