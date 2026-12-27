/*
 * wintab32 bridge for KromoStudio under Wine.
 * Serves Wintab packets from a state file written by kromo_tablet_bridge.py,
 * which reads OpenTabletDriver's virtual artist tablet (evdev).
 */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stddef.h>
#include <stdarg.h>
#include <math.h>

#define DECL_WINELIB_TYPE_AW(x)
#include "wintab.h"

static void wtlog(const char *fmt, ...)
{
    static int enabled = -1;
    if (enabled < 0) {
        char b[4];
        enabled = GetEnvironmentVariableA("KROMO_WT_LOG", b, sizeof(b)) > 0 ? 1 : 0;
    }
    if (!enabled) return;
    char buf[512];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    if (n <= 0) return;
    if (n > (int)sizeof(buf)) n = sizeof(buf);
    HANDLE h = CreateFileA("C:\\kromo_wt_debug.log", FILE_APPEND_DATA,
                           FILE_SHARE_READ | FILE_SHARE_WRITE, NULL,
                           OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return;
    DWORD wr = 0;
    SetFilePointer(h, 0, NULL, FILE_END);
    WriteFile(h, buf, (DWORD)n, &wr, NULL);
    CloseHandle(h);
}

#ifndef CXL_INSIZE
#define CXL_INSIZE 0x0001
#define CXL_INASPECT 0x0002
#define CXL_MARGIN 0x0004
#define CXL_SENSITIVITY 0x0008
#define CXL_SYSOUT 0x0010
#endif

#define STATE_HDR_SIZE 64
#define STATE_SLOT_SIZE 40
#define STATE_SLOTS 256
#define STATE_MAGIC 0x3153544BU /* 'KTS1' little endian */

#pragma pack(push,1)
typedef struct {
    uint32_t seq;
    uint32_t x;
    uint32_t y;
    uint32_t pressure;
    int32_t tiltx;
    int32_t tilty;
    uint32_t buttons;
    uint32_t proximity;
    uint32_t cursor;
    uint32_t reserved;
} StateSlot;

typedef struct {
    uint32_t magic;
    uint32_t seq;
    uint8_t  pad[STATE_HDR_SIZE - 8];
} StateHeader;
#pragma pack(pop)

typedef struct {
    UINT pkContext;
    UINT pkStatus;
    LONG pkTime;
    WTPKT pkChanged;
    UINT pkSerialNumber;
    UINT pkCursor;
    DWORD pkButtons;
    DWORD pkX;
    DWORD pkY;
    DWORD pkZ;
    UINT pkNormalPressure;
    UINT pkTangentPressure;
    ORIENTATION pkOrientation;
    ROTATION pkRotation;
} BPACKET;

#define MAX_CTX 8
typedef struct {
    int used;
    HCTX handle;
    HWND owner;
    LOGCONTEXTW lc;
    int enabled;
    uint32_t last_seq;
    int have_prev;
    BPACKET prev;
    BPACKET queue[STATE_SLOTS];
    int q_head;
    int q_count;
    BPACKET hist[STATE_SLOTS];
    int hist_head;
    int hist_count;
    int prox_announced;
} Ctx;

static Ctx g_ctx[MAX_CTX];
static int g_next_handle = 0x1000;

/* ---- state file ---- */
static HANDLE open_state_file(void)
{
    char path[MAX_PATH];
    DWORD n = GetEnvironmentVariableA("KROMO_TABLET_STATE", path, sizeof(path));
    if (!n || n >= sizeof(path))
        strcpy(path, "C:\\kromo_tablet_state.bin");
    HANDLE h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                           NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    return (h == INVALID_HANDLE_VALUE) ? NULL : h;
}

static int read_at(HANDLE h, void *buf, DWORD n, DWORD off)
{
    DWORD got = 0;
    if (SetFilePointer(h, off, NULL, FILE_BEGIN) == INVALID_SET_FILE_POINTER && GetLastError() != NO_ERROR)
        return 0;
    if (!ReadFile(h, buf, n, &got, NULL) || got != n)
        return 0;
    return 1;
}

static void write_at(HANDLE h, const void *buf, DWORD n, DWORD off)
{
    DWORD wr = 0;
    SetFilePointer(h, off, NULL, FILE_BEGIN);
    WriteFile(h, buf, n, &wr, NULL);
}

static int figure_deg(int x, int y)
{
    double angle = atan2((double)y, (double)x) + 1.57079632679489661923;
    if (angle <= 0) angle += 2 * 3.14159265358979323846;
    return (int)(0.5 + (angle * 1800.0 / 3.14159265358979323846));
}

static LONG scale_for_ctx(LONG in, LONG inOrg, LONG inExt, LONG outOrg, LONG outExt)
{
    if (((inExt > 0) && (outExt > 0)) || ((inExt < 0) && (outExt < 0))) {
        if (inExt == 0) return outOrg;
        return (LONG)(((double)(in - inOrg) * (outExt < 0 ? -outExt : outExt)) / (inExt < 0 ? -inExt : inExt) + outOrg);
    } else {
        if (inExt == 0) return outOrg;
        return (LONG)(((double)((inExt < 0 ? -inExt : inExt) - (in - inOrg)) * (outExt < 0 ? -outExt : outExt)) / (inExt < 0 ? -inExt : inExt) + outOrg);
    }
}

static void enqueue(Ctx *c, const BPACKET *p)
{
    if (c->q_count == STATE_SLOTS) {
        c->q_head = (c->q_head + 1) % STATE_SLOTS;
        c->q_count--;
    }
    int idx = (c->q_head + c->q_count) % STATE_SLOTS;
    c->queue[idx] = *p;
    c->q_count++;
    if (c->hist_count == STATE_SLOTS) {
        c->hist_head = (c->hist_head + 1) % STATE_SLOTS;
        c->hist_count--;
    }
    int hidx = (c->hist_head + c->hist_count) % STATE_SLOTS;
    c->hist[hidx] = *p;
    c->hist_count++;
}

static void build_packet(Ctx *c, const StateSlot *s)
{
    BPACKET p;
    memset(&p, 0, sizeof(p));
    p.pkContext = (UINT)(ULONG_PTR)c->handle;
    p.pkStatus = (s->cursor == 2) ? TPS_INVERT : 0;
    p.pkTime = (LONG)GetTickCount();
    p.pkSerialNumber = s->seq;
    p.pkCursor = s->cursor ? s->cursor : 1;
    p.pkButtons = s->buttons & 0x7; /* bit0 tip, bit1/2 barrel */
    if (!s->proximity)
        p.pkButtons = 0;
    if (!(s->buttons & 1))
        p.pkButtons &= ~1u;

    /* Use the real pointer position mapped to the Windows virtual desktop:
       Kromo mapea Wintab sobre VirtualDesktop, y el puntero (movido por OTD)
       ya esta en esas coordenadas. Fallback: x/y del helper. */
    LONG rawX = (LONG)s->x;
    LONG rawY = (LONG)s->y;
    {
        POINT cp;
        int vx = GetSystemMetrics(SM_XVIRTUALSCREEN), vy = GetSystemMetrics(SM_YVIRTUALSCREEN);
        int vw = GetSystemMetrics(SM_CXVIRTUALSCREEN), vh = GetSystemMetrics(SM_CYVIRTUALSCREEN);
        if (vw > 1 && vh > 1 && GetCursorPos(&cp)) {
            LONG lx = cp.x - vx, ly = cp.y - vy;
            if (lx < 0) lx = 0; if (ly < 0) ly = 0;
            if (lx > vw - 1) lx = vw - 1; if (ly > vh - 1) ly = vh - 1;
            rawX = lx * 262143L / (vw - 1);
            rawY = ly * 262143L / (vh - 1);
        }
    }
    LONG sx = scale_for_ctx(rawX, c->lc.lcInOrgX, c->lc.lcInExtX, c->lc.lcOutOrgX, c->lc.lcOutExtX);
    LONG sy = scale_for_ctx(rawY, c->lc.lcInOrgY, c->lc.lcInExtY, c->lc.lcOutOrgY, c->lc.lcOutExtY);
    if (c->lc.lcOutExtY > 0)
        sy = c->lc.lcOutExtY - sy;
    else if (c->lc.lcOutExtY < 0)
        sy = c->lc.lcOutExtY + sy;
    p.pkX = (DWORD)sx;
    p.pkY = (DWORD)sy;
    p.pkZ = 0;
    p.pkNormalPressure = s->pressure;
    p.pkTangentPressure = 0;

    int tx = s->tiltx, ty = s->tilty;
    if (s->cursor == 2) { tx = -tx; ty = -ty; }
    p.pkOrientation.orAzimuth = figure_deg(tx, ty);
    int maxt = abs(tx) > abs(ty) ? abs(tx) : abs(ty);
    int alt = 1000 - 15 * maxt;
    if (alt < 0) alt = 0;
    p.pkOrientation.orAltitude = (p.pkStatus & TPS_INVERT) ? -alt : alt;
    p.pkOrientation.orTwist = 0;

    /* changed bits */
    p.pkChanged = 0;
    if (!c->have_prev) {
        p.pkChanged = PK_X | PK_Y | PK_BUTTONS | PK_NORMAL_PRESSURE | PK_ORIENTATION | PK_CURSOR | PK_STATUS | PK_SERIAL_NUMBER | PK_TIME;
    } else {
        if (p.pkX != c->prev.pkX) p.pkChanged |= PK_X;
        if (p.pkY != c->prev.pkY) p.pkChanged |= PK_Y;
        if (p.pkButtons != c->prev.pkButtons) p.pkChanged |= PK_BUTTONS;
        if (p.pkNormalPressure != c->prev.pkNormalPressure) p.pkChanged |= PK_NORMAL_PRESSURE;
        if (memcmp(&p.pkOrientation, &c->prev.pkOrientation, sizeof(ORIENTATION))) p.pkChanged |= PK_ORIENTATION;
        if (p.pkCursor != c->prev.pkCursor) p.pkChanged |= PK_CURSOR;
        if (p.pkStatus != c->prev.pkStatus) p.pkChanged |= PK_STATUS;
        p.pkChanged |= PK_SERIAL_NUMBER | PK_TIME;
    }
    p.pkChanged &= c->lc.lcPktData;
    if (p.pkButtons || p.pkNormalPressure) {
        static int plog = 0;
        if (plog++ < 60) wtlog("PKT x=%lu y=%lu pres=%u btn=%lu cur=%u ser=%u changed=%lx\n", (unsigned long)p.pkX, (unsigned long)p.pkY, p.pkNormalPressure, (unsigned long)p.pkButtons, p.pkCursor, p.pkSerialNumber, (unsigned long)p.pkChanged);
    }
    c->prev = p;
    c->have_prev = 1;
    enqueue(c, &p);
    if (c->owner && (c->lc.lcOptions & CXO_MESSAGES)) {
        if (!c->prox_announced) {
            c->prox_announced = 1;
            BOOL okp = PostMessageA(c->owner, _WT_PROXIMITY(c->lc.lcMsgBase), (WPARAM)c->handle, (LPARAM)MAKELPARAM(1, 1));
            wtlog("PostProximity hwnd=%p msg=%x handle=%p lparam=%lx -> %d err=%lu\n", c->owner, _WT_PROXIMITY(c->lc.lcMsgBase), c->handle, (unsigned long)MAKELPARAM(1,1), okp, okp ? 0UL : GetLastError());
        }
    }
}

static void poll_state(Ctx *c)
{
    static unsigned last_logged = 0;
    HANDLE h = open_state_file();
    if (!h) return;
    StateHeader hdr;
    if (!read_at(h, &hdr, sizeof(hdr), 0) || hdr.magic != STATE_MAGIC) {
        CloseHandle(h);
        return;
    }
    uint32_t cur = hdr.seq;
    if (cur != last_logged) { wtlog("  poll: hdr.seq=%u last_seq=%u\n", cur, c->last_seq); last_logged = cur; }
    if (cur != c->last_seq) {
        if (c->last_seq == 0 || cur < c->last_seq || cur - c->last_seq > STATE_SLOTS)
            c->last_seq = cur > 0 ? cur - 1 : 0;
        for (uint32_t s = c->last_seq + 1; s <= cur; s++) {
            StateSlot slot;
            DWORD off = STATE_HDR_SIZE + (s % STATE_SLOTS) * STATE_SLOT_SIZE;
            if (!read_at(h, &slot, sizeof(slot), off) || slot.seq != s)
                continue;
            build_packet(c, &slot);
        }
        c->last_seq = cur;
    }
    CloseHandle(h);
}

/* ---- context helpers ---- */
static Ctx *find_ctx(HCTX h)
{
    for (int i = 0; i < MAX_CTX; i++)
        if (g_ctx[i].used && g_ctx[i].handle == h)
            return &g_ctx[i];
    return NULL;
}

static void fill_default_context(LOGCONTEXTW *lc)
{
    memset(lc, 0, sizeof(*lc));
    lstrcpyW(lc->lcName, L"Kromo OTD Bridge");
    lc->lcOptions = 0x1; /* CXO_SYSTEM */
    lc->lcStatus = 0x4;  /* CXS_ONTOP */
    lc->lcLocks = CXL_INSIZE | CXL_INASPECT | CXL_MARGIN | CXL_SENSITIVITY | CXL_SYSOUT;
    lc->lcMsgBase = 0x7ff0;
    lc->lcDevice = 0;
    lc->lcPktData = PK_TIME | PK_SERIAL_NUMBER | PK_CURSOR | PK_BUTTONS | PK_X | PK_Y |
                    PK_NORMAL_PRESSURE | PK_ORIENTATION;
    lc->lcPktMode = 0;
    lc->lcMoveMask = lc->lcPktData;
    lc->lcBtnDnMask = 0xffffffff;
    lc->lcBtnUpMask = 0xffffffff;
    lc->lcInOrgX = 0; lc->lcInOrgY = 0; lc->lcInOrgZ = 0;
    lc->lcInExtX = 262143; lc->lcInExtY = 262143; lc->lcInExtZ = 0;
    lc->lcOutOrgX = 0; lc->lcOutOrgY = 0; lc->lcOutOrgZ = 0;
    lc->lcOutExtX = GetSystemMetrics(SM_CXVIRTUALSCREEN);
    lc->lcOutExtY = GetSystemMetrics(SM_CYVIRTUALSCREEN);
    if (lc->lcOutExtX <= 0) lc->lcOutExtX = GetSystemMetrics(SM_CXSCREEN);
    if (lc->lcOutExtY <= 0) lc->lcOutExtY = GetSystemMetrics(SM_CYSCREEN);
    lc->lcOutExtZ = 0;
    lc->lcSensX = 65536; lc->lcSensY = 65536; lc->lcSensZ = 65536;
    lc->lcSysMode = 0;
    lc->lcSysOrgX = 0; lc->lcSysOrgY = 0;
    lc->lcSysExtX = lc->lcOutExtX;
    lc->lcSysExtY = lc->lcOutExtY;
    lc->lcSysSensX = 65536; lc->lcSysSensY = 65536;
}

static void context_to_a(const LOGCONTEXTW *in, LOGCONTEXTA *out)
{
    memset(out, 0, sizeof(*out));
    WideCharToMultiByte(CP_ACP, 0, in->lcName, LCNAMELEN, out->lcName, LCNAMELEN, NULL, NULL);
    out->lcName[LCNAMELEN - 1] = 0;
    memcpy(&out->lcOptions, &in->lcOptions, sizeof(LOGCONTEXTW) - offsetof(LOGCONTEXTW, lcOptions));
}

static void context_from_a(const LOGCONTEXTA *in, LOGCONTEXTW *out)
{
    memset(out, 0, sizeof(*out));
    MultiByteToWideChar(CP_ACP, 0, in->lcName, LCNAMELEN, out->lcName, LCNAMELEN);
    out->lcName[LCNAMELEN - 1] = 0;
    memcpy(&out->lcOptions, &in->lcOptions, sizeof(LOGCONTEXTA) - offsetof(LOGCONTEXTA, lcOptions));
}

/* ---- API ---- */
static UINT info_impl(UINT cat, UINT idx, LPVOID out, BOOL wide)
{
    wtlog("WTInfo(%u,%u,%s,out=%p)\n", cat, idx, wide?"W":"A", out);
    if (cat == WTI_DEFSYSCTX && idx == 0) {
        LOGCONTEXTW lc;
        fill_default_context(&lc);
        if (out) {
            if (wide) memcpy(out, &lc, sizeof(LOGCONTEXTW));
            else { LOGCONTEXTA a; context_to_a(&lc, &a); memcpy(out, &a, sizeof(LOGCONTEXTA)); }
        }
        return wide ? (UINT)sizeof(LOGCONTEXTW) : (UINT)sizeof(LOGCONTEXTA);
    }
    if (cat == WTI_DEFCONTEXT && idx == 0) {
        LOGCONTEXTW lc;
        fill_default_context(&lc);
        lc.lcOptions = 0;
        if (out) {
            if (wide) memcpy(out, &lc, sizeof(LOGCONTEXTW));
            else { LOGCONTEXTA a; context_to_a(&lc, &a); memcpy(out, &a, sizeof(LOGCONTEXTA)); }
        }
        return wide ? (UINT)sizeof(LOGCONTEXTW) : (UINT)sizeof(LOGCONTEXTA);
    }
    if (cat == WTI_INTERFACE) {
        if (idx == IFC_WINTABID) {
            if (wide) {
                const WCHAR *s = L"Kromo OTD Wintab Bridge";
                size_t n = (wcslen(s) + 1) * sizeof(WCHAR);
                if (out) memcpy(out, s, n);
                return (UINT)n;
            } else {
                const char *s = "Kromo OTD Wintab Bridge";
                size_t n = strlen(s) + 1;
                if (out) memcpy(out, s, n);
                return (UINT)n;
            }
        }
        if (idx == IFC_SPECVERSION) {
            WORD v = 0x0104;
            if (out) memcpy(out, &v, sizeof(v));
            return sizeof(v);
        }
        if (idx == IFC_IMPLVERSION) {
            WORD v = 0x0104;
            if (out) memcpy(out, &v, sizeof(v));
            return sizeof(v);
        }
        if (idx == IFC_NDEVICES) { UINT v = 1; if (out) memcpy(out, &v, 4); return 4; }
        if (idx == IFC_NCURSORS) { UINT v = 2; if (out) memcpy(out, &v, 4); return 4; }
        if (idx == IFC_NCONTEXTS) { UINT v = 0; if (out) memcpy(out, &v, 4); return 4; }
        if (idx == IFC_CTXOPTIONS) { UINT v = 0; if (out) memcpy(out, &v, 4); return 4; }
        if (idx == IFC_CTXSAVESIZE) { UINT v = 0; if (out) memcpy(out, &v, 4); return 4; }
        if (idx == IFC_NEXTENSIONS) { UINT v = 0; if (out) memcpy(out, &v, 4); return 4; }
        if (idx == IFC_NMANAGERS) { UINT v = 0; if (out) memcpy(out, &v, 4); return 4; }
        return 0;
    }
    if (cat == WTI_DEVICES) {
        switch (idx) {
        case DVC_NAME:
            if (wide) {
                const WCHAR *s = L"OpenTabletDriver Virtual Artist Tablet";
                size_t n = (wcslen(s) + 1) * sizeof(WCHAR);
                if (out) memcpy(out, s, n);
                return (UINT)n;
            } else {
                const char *s = "OpenTabletDriver Virtual Artist Tablet";
                size_t n = strlen(s) + 1;
                if (out) memcpy(out, s, n);
                return (UINT)n;
            }
        case DVC_PNPID:
            if (wide) {
                const WCHAR *s = L"OTD0001";
                size_t n = (wcslen(s) + 1) * sizeof(WCHAR);
                if (out) memcpy(out, s, n);
                return (UINT)n;
            } else {
                const char *s = "OTD0001";
                size_t n = strlen(s) + 1;
                if (out) memcpy(out, s, n);
                return (UINT)n;
            }
        case DVC_HARDWARE: { UINT v = 0x0003; if (out) memcpy(out, &v, 4); return 4; }
        case DVC_NCSRTYPES: { UINT v = 2; if (out) memcpy(out, &v, 4); return 4; }
        case DVC_FIRSTCSR: { UINT v = 1; if (out) memcpy(out, &v, 4); return 4; }
        case DVC_PKTRATE: { UINT v = 200; if (out) memcpy(out, &v, 4); return 4; }
        case DVC_PKTDATA: { WTPKT v = PK_TIME | PK_SERIAL_NUMBER | PK_CURSOR | PK_BUTTONS | PK_X | PK_Y | PK_NORMAL_PRESSURE | PK_ORIENTATION; if (out) memcpy(out, &v, 4); return 4; }
        case DVC_PKTMODE: { WTPKT v = 0; if (out) memcpy(out, &v, 4); return 4; }
        case DVC_CSRDATA: { UINT v = 0; if (out) memcpy(out, &v, 4); return 4; }
        case DVC_XMARGIN: case DVC_YMARGIN: case DVC_ZMARGIN: { UINT v = 0; if (out) memcpy(out, &v, 4); return 4; }
        case DVC_X: {
            AXIS a = {0, 262143, TU_INCHES, 10000};
            if (out) memcpy(out, &a, sizeof(a));
            return sizeof(a);
        }
        case DVC_Y: {
            AXIS a = {0, 262143, TU_INCHES, 10000};
            if (out) memcpy(out, &a, sizeof(a));
            return sizeof(a);
        }
        case DVC_Z: { if (out) memset(out, 0, sizeof(AXIS)); return sizeof(AXIS); }
        case DVC_NPRESSURE: {
            AXIS a = {0, 65535, TU_INCHES, 1};
            if (out) memcpy(out, &a, sizeof(a));
            return sizeof(a);
        }
        case DVC_TPRESSURE: return 0;
        case DVC_ORIENTATION: {
            AXIS a[3] = {{0, 3600, TU_CIRCLE, 3600<<16}, {-1000, 1000, TU_CIRCLE, 3600<<16}, {-1000, 1000, TU_CIRCLE, 3600<<16}};
            if (out) memcpy(out, a, sizeof(a));
            return sizeof(a);
        }
        default: return 0;
        }
    }
    if (cat >= WTI_CURSORS && cat <= WTI_CURSORS + 10) {
        UINT cursor_idx = cat - WTI_CURSORS;
        if (cursor_idx < 1 || cursor_idx > 2) return 0;
        BOOL is_eraser = (cursor_idx == 2);
        switch (idx) {
        case CSR_NAME:
            if (wide) {
                const WCHAR *s = is_eraser ? L"Eraser" : L"Stylus";
                size_t n = (wcslen(s) + 1) * sizeof(WCHAR);
                if (out) memcpy(out, s, n);
                return (UINT)n;
            } else {
                const char *s = is_eraser ? "Eraser" : "Stylus";
                size_t n = strlen(s) + 1;
                if (out) memcpy(out, s, n);
                return (UINT)n;
            }
        case CSR_ACTIVE: { BOOL v = TRUE; if (out) memcpy(out, &v, sizeof(v)); return sizeof(v); }
        case CSR_PKTDATA: { WTPKT v = PK_TIME | PK_SERIAL_NUMBER | PK_CURSOR | PK_BUTTONS | PK_X | PK_Y | PK_NORMAL_PRESSURE | PK_ORIENTATION; if (out) memcpy(out, &v, 4); return 4; }
        case CSR_BUTTONS: { BYTE v = 3; if (out) memcpy(out, &v, 1); return 1; }
        case CSR_BUTTONBITS: { BYTE v = 3; if (out) memcpy(out, &v, 1); return 1; }
        case CSR_BTNNAMES: {
            const char *s = "Tip\0Barrel\0";
            if (out) memcpy(out, s, 10);
            return 10;
        }
        case CSR_BUTTONMAP: { BYTE m[32] = {1,2}; if (out) memcpy(out, m, 32); return 32; }
        case CSR_SYSBTNMAP: { BYTE m[32] = {0x01,0x04}; if (out) memcpy(out, m, 32); return 32; }
        case CSR_NPBUTTON: { BYTE v = 1; if (out) memcpy(out, &v, 1); return 1; }
        case CSR_NPBTNMARKS: { UINT v[2] = {0, 1}; if (out) memcpy(out, v, sizeof(v)); return sizeof(v); }
        case CSR_NPRESPONSE: return 0;
        case CSR_TPBUTTON: { BYTE v = 0; if (out) memcpy(out, &v, 1); return 1; }
        case CSR_TPBTNMARKS: { UINT v[2] = {0,0}; if (out) memcpy(out, v, sizeof(v)); return sizeof(v); }
        case CSR_TPRESPONSE: return 0;
        case CSR_PHYSID: { DWORD v = cursor_idx; if (out) memcpy(out, &v, 4); return 4; }
        case CSR_MODE: { UINT v = 0; if (out) memcpy(out, &v, 4); return 4; }
        case CSR_MINPKTDATA: { WTPKT v = PK_X | PK_Y | PK_BUTTONS | PK_NORMAL_PRESSURE; if (out) memcpy(out, &v, 4); return 4; }
        case CSR_MINBUTTONS: { BYTE v = 1; if (out) memcpy(out, &v, 1); return 1; }
        case CSR_CAPABILITIES: { UINT v = 0; if (out) memcpy(out, &v, 4); return 4; }
        case CSR_TYPE: { UINT v = is_eraser ? 0x82a : 0x822; if (out) memcpy(out, &v, 4); return 4; }
        default: return 0;
        }
    }
    if (cat == WTI_STATUS) return 0;
    return 0;
}

UINT WINAPI WTInfoA(UINT cat, UINT idx, LPVOID out) { return info_impl(cat, idx, out, FALSE); }
UINT WINAPI WTInfoW(UINT cat, UINT idx, LPVOID out) { return info_impl(cat, idx, out, TRUE); }

HCTX WINAPI WTOpenW(HWND hwnd, LPLOGCONTEXTW lc, BOOL enable)
{
    if (lc) wtlog("WTOpenW hwnd=%p enable=%d pktdata=%lx in=%ld,%ld,%ld out=%ld,%ld,%ld sys=%ld,%ld opt=%lx mode=%lx movemask=%lx\n", hwnd, enable, lc->lcPktData, lc->lcInExtX, lc->lcInExtY, lc->lcInExtZ, lc->lcOutExtX, lc->lcOutExtY, lc->lcOutExtZ, lc->lcSysExtX, lc->lcSysExtY, lc->lcOptions, lc->lcPktMode, lc->lcMoveMask);
    if (lc) wtlog("  lcMsgBase=%x hwndOwner=%p\n", lc->lcMsgBase, hwnd);
    if (!lc) return NULL;
    for (int i = 0; i < MAX_CTX; i++) {
        if (!g_ctx[i].used) {
            Ctx *c = &g_ctx[i];
            memset(c, 0, sizeof(*c));
            c->used = 1;
            c->handle = (HCTX)(ULONG_PTR)(g_next_handle++);
            c->owner = hwnd;
            c->lc = *lc;
            c->enabled = enable ? 1 : 0;
            c->last_seq = 0;
            /* start from latest state */
            HANDLE h = open_state_file();
            if (h) {
                StateHeader hdr;
                if (read_at(h, &hdr, sizeof(hdr), 0) && hdr.magic == STATE_MAGIC)
                    c->last_seq = hdr.seq;
                CloseHandle(h);
            }
            return c->handle;
        }
    }
    return NULL;
}

HCTX WINAPI WTOpenA(HWND hwnd, LPLOGCONTEXTA lc, BOOL enable)
{
    wtlog("WTOpenA hwnd=%p lc=%p enable=%d pktdata=%lx\n", hwnd, lc, enable, lc?lc->lcPktData:0);
    if (!lc) return NULL;
    LOGCONTEXTW w;
    context_from_a(lc, &w);
    return WTOpenW(hwnd, &w, enable);
}

BOOL WINAPI WTClose(HCTX h)
{
    Ctx *c = find_ctx(h);
    if (!c) return FALSE;
    memset(c, 0, sizeof(*c));
    return TRUE;
}

BOOL WINAPI WTEnable(HCTX h, BOOL enable)
{
    wtlog("WTEnable h=%p enable=%d\n", h, enable);
    Ctx *c = find_ctx(h);
    if (!c) return FALSE;
    if (!enable) { c->q_count = 0; c->q_head = 0; }
    c->enabled = enable ? 1 : 0;
    return TRUE;
}

BOOL WINAPI WTOverlap(HCTX h, BOOL totop)
{
    Ctx *c = find_ctx(h);
    if (!c) return FALSE;
    c->lc.lcStatus = totop ? 0x4 : 0x2;
    return TRUE;
}

BOOL WINAPI WTGetA(HCTX h, LPLOGCONTEXTA out)
{
    wtlog("WTGetA h=%p\n", h);
    Ctx *c = find_ctx(h);
    if (!c || !out) return FALSE;
    context_to_a(&c->lc, out);
    return TRUE;
}

BOOL WINAPI WTGetW(HCTX h, LPLOGCONTEXTW out)
{
    Ctx *c = find_ctx(h);
    if (!c || !out) return FALSE;
    *out = c->lc;
    return TRUE;
}

BOOL WINAPI WTSetA(HCTX h, LPLOGCONTEXTA in)
{
    Ctx *c = find_ctx(h);
    if (!c || !in) return FALSE;
    context_from_a(in, &c->lc);
    return TRUE;
}

BOOL WINAPI WTSetW(HCTX h, LPLOGCONTEXTW in)
{
    Ctx *c = find_ctx(h);
    if (!c || !in) return FALSE;
    c->lc = *in;
    return TRUE;
}

int WINAPI WTQueueSizeGet(HCTX h)
{
    wtlog("WTQueueSizeGet h=%p\n", h);
    Ctx *c = find_ctx(h);
    return c ? STATE_SLOTS : 0;
}

BOOL WINAPI WTQueueSizeSet(HCTX h, int size)
{
    wtlog("WTQueueSizeSet h=%p size=%d\n", h, size);
    Ctx *c = find_ctx(h);
    (void)size;
    return c ? TRUE : FALSE;
}

static BYTE *put(BYTE *p, const void *src, size_t n)
{
    memcpy(p, src, n);
    return p + n;
}

static BYTE *copy_packet(const Ctx *c, BYTE *p, const BPACKET *pk)
{
    WTPKT mask = c->lc.lcPktData;
    if (mask & PK_CONTEXT) { UINT v = pk->pkContext; p = put(p, &v, 4); }
    if (mask & PK_STATUS) p = put(p, &pk->pkStatus, 4);
    if (mask & PK_TIME) p = put(p, &pk->pkTime, sizeof(LONG));
    if (mask & PK_CHANGED) p = put(p, &pk->pkChanged, sizeof(WTPKT));
    if (mask & PK_SERIAL_NUMBER) p = put(p, &pk->pkSerialNumber, 4);
    if (mask & PK_CURSOR) p = put(p, &pk->pkCursor, 4);
    if (mask & PK_BUTTONS) p = put(p, &pk->pkButtons, sizeof(DWORD));
    if (mask & PK_X) p = put(p, &pk->pkX, sizeof(DWORD));
    if (mask & PK_Y) p = put(p, &pk->pkY, sizeof(DWORD));
    if (mask & PK_Z) p = put(p, &pk->pkZ, sizeof(DWORD));
    if (mask & PK_NORMAL_PRESSURE) p = put(p, &pk->pkNormalPressure, 4);
    if (mask & PK_TANGENT_PRESSURE) p = put(p, &pk->pkTangentPressure, 4);
    if (mask & PK_ORIENTATION) p = put(p, &pk->pkOrientation, sizeof(ORIENTATION));
    if (mask & PK_ROTATION) p = put(p, &pk->pkRotation, sizeof(ROTATION));
    return p;
}

int WINAPI WTPacketsGet(HCTX h, int maxpkts, LPVOID pkts)
{
    static int ncall = 0; int _c = ++ncall;
    if (_c <= 5 || (_c % 500) == 0) wtlog("WTPacketsGet#%d h=%p max=%d\n", _c, h, maxpkts);
    Ctx *c = find_ctx(h);
    if (!c || !c->enabled) { if (_c <= 5) wtlog("  -> no ctx/enabled\n"); return 0; }
    poll_state(c);
    if (!pkts || maxpkts <= 0) return c->q_count < maxpkts ? c->q_count : maxpkts;
    int n = 0;
    BYTE *p = (BYTE *)pkts;
    while (n < maxpkts && c->q_count > 0) {
        p = copy_packet(c, p, &c->queue[c->q_head]);
        c->q_head = (c->q_head + 1) % STATE_SLOTS;
        c->q_count--;
        n++;
    }
    if (n > 0 || _c <= 5) wtlog("  -> ret %d (q=%d last=%u)\n", n, c->q_count, c->last_seq);
    return n;
}

int WINAPI WTPacketsPeek(HCTX h, int maxpkts, LPVOID pkts)
{
    Ctx *c = find_ctx(h);
    if (!c || !c->enabled) return 0;
    poll_state(c);
    int n = 0;
    BYTE *p = (BYTE *)pkts;
    while (n < maxpkts && n < c->q_count) {
        int idx = (c->q_head + n) % STATE_SLOTS;
        p = copy_packet(c, p, &c->queue[idx]);
        n++;
    }
    return n;
}

BOOL WINAPI WTPacket(HCTX h, UINT serial, LPVOID buf)
{
    static int wpcalls = 0;
    if (++wpcalls <= 10) wtlog("WTPacket#%d h=%p serial=%u buf=%p\n", wpcalls, h, serial, buf);
    Ctx *c = find_ctx(h);
    if (!c || !buf) return FALSE;
    poll_state(c);
    for (int i = 0; i < c->q_count; i++) {
        int idx = (c->q_head + i) % STATE_SLOTS;
        if (c->queue[idx].pkSerialNumber == serial) {
            copy_packet(c, (BYTE *)buf, &c->queue[idx]);
            if (wpcalls <= 10) wtlog("  WTPacket from queue OK\n");
            return TRUE;
        }
    }
    for (int i = 0; i < c->hist_count; i++) {
        int idx = (c->hist_head + i) % STATE_SLOTS;
        if (c->hist[idx].pkSerialNumber == serial) {
            copy_packet(c, (BYTE *)buf, &c->hist[idx]);
            if (wpcalls <= 10) wtlog("  WTPacket from history OK\n");
            return TRUE;
        }
    }
    if (wpcalls <= 10) wtlog("  WTPacket MISS\n");
    return FALSE;
}

BOOL APIENTRY DllMain(HANDLE mod, DWORD reason, LPVOID reserved)
{
    (void)mod; (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        memset(g_ctx, 0, sizeof(g_ctx));
    }
    return TRUE;
}
