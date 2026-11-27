/*
 * ============================================================================
 * Wii Golf Save Pusher
 * ============================================================================
 * Laser Sports2.dat direkt fran NAND och skickar den over TCP till en
 * lyssnande process pa Raspberry Pi (se wii_push_receiver.py). Avslutar
 * med att chainloada tillbaka till Wii-menyn via Priiloader.
 *
 * VIKTIGT - justera innan kompilering:
 *   - PI_IP: din Raspberry Pis IP-adress
 *   - PI_PORT: maste matcha LISTEN_PORT i wii_push_receiver.py
 *   - SAVE_PATH: byt title-ID om du har NTSC-skivan (525a5445 istf 525a5450)
 *   - MAX_FILE_SIZE: hoj om save-filen vaxer over 512 KB
 *
 * Utskrift: vid normal korning visas bara animationen och ett slumpmassigt
 * meddelande. All statustext buffras i minnet och skrivs ut FORST om nagot
 * gar fel - da far du hela forloppet pa skarmen for felsokning.
 *
 * Bygg med devkitPPC + libogc:
 *   make
 * ============================================================================
 */

#include <gccore.h>
#include <wiiuse/wpad.h>
#include <network.h>
#include <ogc/isfs.h>
#include <sys/socket.h>       // SOCK_NONBLOCK - not declared in network.h
#include <ogc/lwp_watchdog.h> // gettime() - anvands for att sa slumpgeneratorn
#include <errno.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

// Animationsdata ligger i egen fil for att halla den har filen lasbar.
#include "animation.h"

// --- Konfiguration ----------------------------------------------------------

#define PI_IP "192.168.1.23" // <-- BYT till din Raspberry Pis IP
#define PI_PORT 5555         // maste matcha wii_push_receiver.py
#define SAVE_PATH "/title/00010000/525a5450/data/Sports2.dat"
#define MAX_FILE_SIZE (512 * 1024) // 512 KB - god marginal over ~382 KB
#define HOLD_FRAMES_TO_EXIT 90

// --- Loggbuffert ------------------------------------------------------------
// I stallet for att skriva statustext direkt till skarmen samlar vi den har.
// Vid lyckad korning slangs den osedd; vid fel skrivs allt ut pa en gang.

#define LOG_MAX_LINES 40
#define LOG_LINE_LEN 80

static char log_lines[LOG_MAX_LINES][LOG_LINE_LEN];
static int log_count = 0;

// Fungerar som printf men skriver till bufferten i stallet for skarmen.
// Radar over LOG_MAX_LINES kastas - i praktiken loggar vi ~12 rader.
static void logmsg(const char *fmt, ...)
{
    if (log_count >= LOG_MAX_LINES)
        return;

    va_list args;
    va_start(args, fmt);
    vsnprintf(log_lines[log_count], LOG_LINE_LEN, fmt, args);
    va_end(args);

    log_count++;
}

// Skriver ut hela den buffrade loggen. Anropas bara i felfall.
static void dump_log(void)
{
    printf("\x1b[2J\x1b[H"); // rensa skarmen och borja uppifran
    printf("  Nagot gick fel. Har ar vad som hande:\n\n");
    for (int i = 0; i < log_count; i++)
    {
        printf("  %s\n", log_lines[i]);
    }
}

// --- Slumpmassiga meddelanden -----------------------------------------------

static const char *GREETINGS[] = {
    "Fore!",
    "Dags att rakna slagen...",
    "Hoppas det blev birdie.",
    "Scorekortet hamtas...",
    "Lat oss se hur det gick.",
    "Statistiken vantar.",
    "Ingen fusk har inte.",
    "Wuhu Island rapporterar in.",
    "Kollar om nagon slog rekordet.",
    "Bunkrarna gommer inga hemligheter."};

static const char *FAREWELLS[] = {
    "Snyggt spelat!",
    "Datan ar i sakra hander.",
    "Tills nasta runda.",
    "Rekorden ar bokforda.",
    "Pi:n har fatt sitt.",
    "Klart som korvspad.",
    "Nu vet vi hur det gick.",
    "Scorekortet ar arkiverat."};

#define ARRAY_LEN(a) (sizeof(a) / sizeof((a)[0]))

static void init_random(void)
{
    srand((unsigned int)(gettime() & 0xFFFFFFFF));
}

static const char *pick_random(const char **list, size_t count)
{
    return list[rand() % count];
}

// --- Video ------------------------------------------------------------------

static void *xfb = NULL;
static GXRModeObj *rmode = NULL;

static void init_video(void)
{
    VIDEO_Init();
    rmode = VIDEO_GetPreferredMode(NULL);
    xfb = MEM_K0_TO_K1(SYS_AllocateFramebuffer(rmode));
    console_init(xfb, 20, 20, rmode->fbWidth, rmode->xfbHeight,
                 rmode->fbWidth * VI_DISPLAY_PIX_SZ);
    VIDEO_Configure(rmode);
    VIDEO_SetNextFramebuffer(xfb);
    VIDEO_SetBlack(FALSE);
    VIDEO_Flush();
    VIDEO_WaitVSync();
    if (rmode->viTVMode & VI_NON_INTERLACE)
        VIDEO_WaitVSync();
}

// --- Animation --------------------------------------------------------------

// Hur manga vsyncs varje bildruta visas. PAL kor 50 Hz, sa 4 vsyncs = ca
// 80 ms per steg. Hoj for langsammare animation.
#define ANIM_HOLD_VSYNCS 4
#define ANIM_TICK_MS 80 // ungefarlig varaktighet av ett anim_tick()

// Hur lange vi forsoker ansluta innan vi ger upp. En avstangd Pi svarar
// inte alls - paketen forsvinner och TCP fortsatter forsoka pa egen hand,
// sa utan tak hanger konsolen och maste startas om med RESET.
// 125 tick a 80 ms = ungefar 10 sekunder.
#define CONNECT_TIMEOUT_TICKS 125

// Animationen delas i tva halvor:
//   0 .. ANIM_HOVER_HI   svingen och bollen pa vag genom luften
//   ANIM_FINALE_START .. bollen rullar fram, trillar i, golfaren jublar
// Medan NAND lases och natverket kopplar upp svavar bollen mellan
// ANIM_HOVER_LO och ANIM_HOVER_HI - den landar forst nar arbetet ar klart.
#define ANIM_HOVER_LO 12
#define ANIM_HOVER_HI 13
#define ANIM_FINALE_START 14

static int anim_pos = 0;
static const char *anim_status = "";

static void anim_draw(int frame)
{
    printf("\x1b[H"); // markoren hem - vi skriver over forra bildrutan
    for (int r = 0; r < ANIM_ROWS; r++)
    {
        // %-60s fyller ut raden sa att tecken fran forra bildrutan inte
        // blir kvar pa skarmen.
        printf("%-60s\n", ANIMATION[frame][r]);
    }
    printf("\n  %-58s\n", anim_status);
}

static void anim_hold(void)
{
    for (int v = 0; v < ANIM_HOLD_VSYNCS; v++)
    {
        VIDEO_WaitVSync();
    }
}

// Ett steg framat. Nar svingen ar klar pendlar bollen mellan tva bildrutor
// sa att flaggan fortsatter vaja och bilden inte ser frusen ut.
static void anim_tick(void)
{
    anim_draw(anim_pos);
    anim_hold();

    if (anim_pos < ANIM_HOVER_LO)
    {
        anim_pos++;
    }
    else
    {
        anim_pos = (anim_pos == ANIM_HOVER_LO) ? ANIM_HOVER_HI : ANIM_HOVER_LO;
    }
}

// Ersatter usleep() i vantloopar: animerar i stallet for att bara vanta.
static void anim_wait_ms(int ms)
{
    int ticks = ms / ANIM_TICK_MS;
    if (ticks < 1)
        ticks = 1;
    for (int i = 0; i < ticks; i++)
    {
        anim_tick();
    }
}

// Spelar upp slutet: bollen rullar fram, trillar i halet, armarna upp.
static void anim_finale(void)
{
    for (int f = ANIM_FINALE_START; f < ANIM_FRAMES; f++)
    {
        anim_draw(f);
        anim_hold();
    }
}

// --- Stadfunktion -----------------------------------------------------------

static bool isfs_initialized = false;
static s32 open_socket = -1;

static void cleanup(void)
{
    if (open_socket >= 0)
    {
        net_close(open_socket);
        open_socket = -1;
    }
    if (isfs_initialized)
    {
        ISFS_Deinitialize();
        isfs_initialized = false;
    }
    usleep(200000);
}

// --- Avsluta och atergo till menyn ------------------------------------------

// Skriver Priiloaders magic word och startar om mot Wii-menyn.
// Utan det har skulle appen loopa: golf_pusher -> Wii-meny -> Priiloader
// -> golf_pusher -> ... Vardet "Pune" (0x50756E65) sager at Priiloader att
// hoppa over autoboot just den har gangen. DCFlushRange synkar skrivningen
// till fysiskt minne sa att Priiloader ser vardet och inte en cachad nolla.
static void boot_system_menu(void)
{
    volatile u32 *magic = (volatile u32 *)0x8132FFFB;
    *magic = 0x50756E65;
    DCFlushRange((void *)0x8132FFFB, 4);

    SYS_ResetSystem(SYS_RETURNTOMENU, 0, 0);
}

// Vid FEL: dumpar hela loggen och vantar pa att du haller in A, sa du hinner
// lasa vad som gick snett.
static void fail_and_wait(void)
{
    cleanup();
    dump_log();

    printf("\n  Hall in A-knappen i ~1.5 sek for att avsluta.\n");

    u32 held_frames = 0;
    while (1)
    {
        WPAD_ScanPads();
        if (WPAD_ButtonsHeld(WPAD_CHAN_0) & WPAD_BUTTON_A)
        {
            held_frames++;
        }
        else
        {
            held_frames = 0;
        }
        if (held_frames >= HOLD_FRAMES_TO_EXIT)
            break;
        VIDEO_WaitVSync();
    }

    boot_system_menu();
}

// Vid LYCKAT avslut: bollen landar i halet, sen ett slumpmassigt
// meddelande. Loggen slangs osedd.
static void finish_and_return(void)
{
    cleanup();

    anim_status = pick_random(FAREWELLS, ARRAY_LEN(FAREWELLS));
    anim_finale();

    sleep(2);
    boot_system_menu();
}

// --- Anslutning med tidsgrans --------------------------------------------

#define CONNECT_TIMED_OUT (-1000) // eget felvarde, krockar inte med IOS

/**
 * Ansluter till Pi:n utan att kunna hanga sig.
 *
 * Tre fall ser olika ut pa natverksnivan:
 *
 *   Pi:n svarar          anslutningen gar igenom pa millisekunder
 *   tjansten ar nere     maskinen sager aktivt nej, ECONNREFUSED direkt
 *   Pi:n ar avstangd     ingen svarar alls, och det ar har det hanger sig
 *
 * Det sista fallet loses genom att satta socketen i icke-blockerande lage.
 * Da returnerar net_connect direkt i stallet for att vanta, och vi pollar
 * sjalva tills anslutningen ar klar eller tiden gatt ut.
 *
 * Pollningen drivs av anim_tick(), sa animationen fortsatter rulla medan
 * vi vantar - samma monster som vantloopen for natverksinitieringen.
 *
 * Returnerar 0 vid lyckad anslutning, CONNECT_TIMED_OUT vid tidsgrans,
 * och IOS felkod vid andra fel.
 */
static s32 connect_with_timeout(s32 sock, struct sockaddr_in *addr)
{
    // The socket is already non-blocking - see net_socket() in main()
    s32 r = net_connect(sock, (struct sockaddr *)addr, sizeof(*addr));
    if (r == 0)
        return 0; // ovanligt, men kan handa lokalt
    if (r != -EINPROGRESS)
        return r; // t.ex. ECONNREFUSED - direkt nej

    for (s32 i = 0; i < CONNECT_TIMEOUT_TICKS; i++)
    {
        anim_tick();

        // Att anropa net_connect igen ar sattet att fraga hur det gar.
        // Det vanliga alternativet, getsockopt med SO_ERROR, finns inte
        // palitligt i libogc.
        r = net_connect(sock, (struct sockaddr *)addr, sizeof(*addr));

        if (r == 0 || r == -EISCONN)
        {
            return 0;
        }
        if (r != -EALREADY && r != -EINPROGRESS)
            return r;
    }

    return CONNECT_TIMED_OUT;
}

// How many waits in a row are allowed before giving up on the transfer.
//
// -EAGAIN just means the send buffer is momentarily full, which happens
// constantly over the Wii's wifi - the whole 390 KB takes several seconds
// and spends most of that waiting. Only an UNBROKEN run of waits means
// the other end has actually stopped reading.
//
// 60 ticks at 80 ms is roughly five seconds of complete silence.
#define SEND_STALL_LIMIT 60

// Largest amount handed to net_write in one call.
//
// libogc's network functions cannot take large writes: the WiiBrew page
// for PyOGC notes that 1024 works while 8192 returns a socket error, and
// that this is a limitation of the net functions themselves.
// https://wiibrew.org/wiki/WiiPy
//
// Asking for all 390 KB at once made net_write answer -EAGAIN forever
// without ever accepting a single byte.
#define SEND_CHUNK 1024

/**
 * Sends the whole buffer over a non-blocking socket.
 *
 * net_write on a non-blocking socket sends what fits in the send buffer
 * right now and returns that count - often less than asked for. Looping
 * until everything is gone is therefore required, not optional.
 *
 * The stall counter resets on every byte that gets through, so a slow
 * transfer is allowed to take as long as it needs. Only a peer that goes
 * quiet for SEND_STALL_LIMIT ticks in a row aborts it.
 */
static bool send_all(s32 sock, const void *data, s32 len)
{
    const u8 *p = (const u8 *)data;
    s32 sent = 0;
    s32 stalls = 0;
    s32 last_code = 0; // for the log: what the final failure was

    while (sent < len)
    {
        s32 want = len - sent;
        if (want > SEND_CHUNK)
            want = SEND_CHUNK;

        s32 n = net_write(sock, (void *)(p + sent), want);

        if (n > 0)
        {
            sent += n;
            stalls = 0; // progress - the clock starts over
            continue;
        }

        // Anything that is not progress is treated as "try again". Zero
        // means nothing fit in the send buffer, and libogc sits on top of
        // IOS - it does not always return the POSIX -EAGAIN we expect, so
        // assuming a specific code would abort valid transfers.
        //
        // A peer that has really gone away shows up as an unbroken run of
        // these, which the stall limit below catches.
        last_code = n;

        if (stalls == 0)
        {
            logmsg("Forsta stall vid %ld av %ld, kod %ld",
                   (long)sent, (long)len, (long)n);
        }

        if (++stalls > SEND_STALL_LIMIT)
        {
            logmsg("Overforingen tystnade: %ld av %ld byte skickade",
                   (long)sent, (long)len);
            logmsg("Sista svaret fran net_write: %ld", (long)last_code);
            return false;
        }
        anim_tick();
    }

    // Logged on success too - it costs nothing and tells us whether the
    // transfer needed any waiting at all
    logmsg("Skickade %ld byte, %ld vantecykler pa slutet",
           (long)sent, (long)stalls);
    return true;
}

// --- Huvudprogram -----------------------------------------------------------

int main(int argc, char **argv)
{
    static u8 filebuf[MAX_FILE_SIZE] ATTRIBUTE_ALIGN(32);
    s32 bytes_read = -1;

    init_video();
    WPAD_Init();
    init_random();

    // Animationen startar har och drivs framat av vantlooparna nedan -
    // bollen ar i luften sa lange arbetet pagar.
    anim_status = pick_random(GREETINGS, ARRAY_LEN(GREETINGS));
    printf("\x1b[2J");
    anim_tick();

    // Harifran och ner gar all statustext till loggbufferten i stallet for
    // skarmen. Anvand logmsg() - inte printf() - for allt som bara ar
    // intressant vid felsokning.

    // STEG 1: Montera NAND
    logmsg("Monterar NAND...");
    if (ISFS_Initialize() < 0)
    {
        logmsg("FEL: ISFS_Initialize misslyckades.");
        fail_and_wait();
    }
    isfs_initialized = true;

    // STEG 2: Las save-filen
    logmsg("Laser save-fil: %s", SAVE_PATH);
    s32 fd = ISFS_Open(SAVE_PATH, ISFS_OPEN_READ);
    if (fd < 0)
    {
        logmsg("FEL: kunde inte oppna save-fil (kod %ld)", (long)fd);
        logmsg("Vanligaste orsaken: fel title-ID (PAL/NTSC).");
        fail_and_wait();
    }

    bytes_read = ISFS_Read(fd, filebuf, MAX_FILE_SIZE);
    ISFS_Close(fd);
    ISFS_Deinitialize();
    isfs_initialized = false;

    if (bytes_read <= 0)
    {
        logmsg("FEL: lasfel (kod %ld)", (long)bytes_read);
        fail_and_wait();
    }
    logmsg("Laste %ld byte fran NAND.", (long)bytes_read);

    if (bytes_read == MAX_FILE_SIZE)
    {
        logmsg("VARNING: filen fyllde hela bufferten - hoj MAX_FILE_SIZE.");
    }

    // STEG 3: Initiera natverket
    // HBC haller ibland kvar natverksstacken en stund efter att appen
    // startat, sa vi vantar innan vi forsoker. Vantan animeras - det ar
    // har svingen hinner spelas upp.
    logmsg("Initierar natverk...");
    anim_wait_ms(2000);

    s32 net_result;
    s32 retries = 0;
    while ((net_result = net_init()) == -EAGAIN && retries < 150)
    {
        anim_tick(); // ett animationssteg i stallet for usleep(100000)
        retries++;
    }

    if (net_result < 0)
    {
        logmsg("FEL: natverksinit misslyckades efter %ld forsok (kod %ld)",
               (long)retries, (long)net_result);
        fail_and_wait();
    }
    logmsg("Natverk OK efter %ld forsok.", (long)retries);

    // net_init() kan lyckas medan natverket fortfarande satter upp sig.
    // net_gethostip() returnerar var faktiska IP - forst nar den ar
    // icke-noll ar natverket redo. Samma kontroll som ftpii lade till i
    // version 0.0.15 for att losa opalitlig natverksinit.
    u32 ip = 0;
    retries = 0;
    while ((ip = net_gethostip()) == 0 && retries < 100)
    {
        anim_tick();
        retries++;
    }
    if (ip == 0)
    {
        logmsg("FEL: fick aldrig nagon IP-adress.");
        fail_and_wait();
    }
    logmsg("IP: %u.%u.%u.%u", (ip >> 24) & 0xFF, (ip >> 16) & 0xFF,
           (ip >> 8) & 0xFF, ip & 0xFF);

    // STEG 4: Anslut och skicka till Pi
    logmsg("Ansluter till %s:%d...", PI_IP, PI_PORT);

    // SOCK_NONBLOCK from the start: libogc has no working fcntl for this,
    // so the mode cannot be changed after the socket exists
    open_socket = net_socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK, IPPROTO_IP);
    if (open_socket < 0)
    {
        logmsg("FEL: kunde inte skapa socket.");
        fail_and_wait();
    }

    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons(PI_PORT);
    addr.sin_addr.s_addr = inet_addr(PI_IP);

    s32 conn = connect_with_timeout(open_socket, &addr);
    if (conn < 0)
    {
        if (conn == CONNECT_TIMED_OUT)
        {
            logmsg("FEL: Pi:n svarade inte inom 10 sekunder.");
            logmsg("Ar den pastagen och pa samma natverk?");
        }
        else
        {
            logmsg("FEL: kunde inte ansluta till Pi (kod %ld).", (long)conn);
            logmsg("Kor wii_push_receiver.py pa Pi:n? Ratt IP och port?");
        }
        fail_and_wait();
    }

    // Vart eget protokoll: forst 4 byte filstorlek (big-endian), sen datan.
    u32 size_be = htonl((u32)bytes_read);
    if (!send_all(open_socket, &size_be, sizeof(size_be)) ||
        !send_all(open_socket, filebuf, bytes_read))
    {
        logmsg("FEL: overforingen avbrots.");
        logmsg("Tog Pi:n emot bara en del av filen?");
        fail_and_wait();
    }

    net_close(open_socket);
    open_socket = -1;

    logmsg("Skickade %ld byte till Pi.", (long)bytes_read);

    // STEG 5: Tillbaka till menyn
    finish_and_return();

    return 0;
}