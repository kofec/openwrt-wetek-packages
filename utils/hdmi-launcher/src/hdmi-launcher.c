#define _GNU_SOURCE
#include <cairo.h>
#include <cairo-ft.h>
#include <ctype.h>
#include <dirent.h>
#include <drm_fourcc.h>
#include <errno.h>
#include <fcntl.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include <json-c/json.h>
#include <linux/cec.h>
#include <linux/input.h>
#include <math.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>

#ifndef CAIRO_HAS_PNG_FUNCTIONS
#include <png.h>
#endif

#define LOGICAL_W 1920.0
#define LOGICAL_H 1080.0
#define MAX_TILES 3
#define MAX_INPUT_DEVS 16
#define STATS_POLL_MS 3000
#define HDMI_OFF_DELAY_MS 10000
/* exit status for hdmi-session-manager: the HDMI sink went away */
#define EXIT_HDMI_GONE 3
#define TOAST_DURATION_MS 6000

#define DEFAULT_STATE_FILE "/tmp/hdmi_next_session"
#define LAST_MSG_FILE "/tmp/hdmi_last_msg"
#define LANG_CONF_FILE "/etc/hdmi-launcher/lang"
#define RRD_IMG_PATH "/tmp/net.png"
#define RRD_ERR_PATH "/tmp/hdmi_rrd.err"
#define RRD_SCRIPT "/usr/bin/hdmi-gen-rrd.sh"

#define BIT_TEST(arr, bit) (((arr)[(bit) / 8] >> ((bit) % 8)) & 1)

static volatile sig_atomic_t g_running = 1;

typedef enum {
    LANG_EN = 0,
    LANG_PL = 1
} UiLang;

enum {
    ACT_NONE = 0,
    ACT_LEFT,
    ACT_RIGHT,
    ACT_UP,
    ACT_DOWN,
    ACT_OK,
    ACT_BACK,
    ACT_REFRESH,
    ACT_TOGGLE_LANG,
    ACT_TILE_1,
    ACT_TILE_2,
    ACT_TILE_3,
    ACT_TILE_4,
    ACT_TILE_5,
    ACT_TILE_6
};

typedef struct {
    const char *id;
    const char *label_en;
    const char *label_pl;
} RrdChartDef;

typedef struct {
    const char *arg;
    const char *label_en;
    const char *label_pl;
} RrdSpanDef;

#define RRD_CHART_COUNT 6
#define RRD_SPAN_COUNT 3

static const RrdChartDef RRD_CHARTS[RRD_CHART_COUNT] = {
    { "net",     "Net",  "Sie\xC4\x87" },
    { "temp",    "Temp", "Temp" },
    { "cpu",     "CPU",  "CPU" },
    { "cpufreq", "MHz",  "MHz" },
    { "mem",     "RAM",  "RAM" },
    { "load",    "Load", "Load" }
};

static const RrdSpanDef RRD_SPANS[RRD_SPAN_COUNT] = {
    { "-2h",  "2h",     "2h" },
    { "-24h", "24h",    "24h" },
    { "-7d",  "7 days", "7 dni" }
};

typedef struct {
    double r, g, b;
} ColorRGB;

typedef struct {
    uint32_t width;
    uint32_t height;
    uint32_t pitch;
    uint64_t size;
    uint32_t handle;
    uint32_t fb_id;
    uint8_t *map;
    cairo_surface_t *surface;
} DumbBuf;

typedef struct {
    int fd;
    char dev_path[32];
    uint32_t conn_id;
    uint32_t crtc_id;
    drmModeModeInfo mode;
    drmModeCrtcPtr saved_crtc;
    DumbBuf bufs[2];
    int front;
    bool mode_set;
    bool use_page_flip;
    char status_path[64];
    bool output_off;
    uint64_t disc_since;
} DrmDisplay;

typedef struct {
    int fd;
    int event_num;
} InputDev;

typedef struct {
    InputDev devs[MAX_INPUT_DEVS];
    int count;
} InputSet;

typedef struct {
    int fd;
    uint16_t phys_addr;
    uint8_t log_addr;
} CecClient;

typedef struct {
    char hostname[64];
    bool has_wan;
    bool wan_up;
    char wan_ip[48];
    bool lan_up;
    char lan_ip[48];
    bool has_temp;
    float temp_c;
    float load_1m;
    int ram_used_mb;
    int ram_total_mb;
    char clock_str[16];
} SystemStats;

typedef struct {
    const char *title_en;
    const char *title_pl;
    const char *subtitle_en;
    const char *subtitle_pl;
    const char *action;
    ColorRGB accent;
    int icon_type; /* 0 = kodi, 1 = enigma2, 2 = chart */
} MenuTile;

typedef struct {
    FT_Library ft_lib;
    FT_Face ft_regular;
    FT_Face ft_bold;
    cairo_font_face_t *face_regular;
    cairo_font_face_t *face_bold;
    bool synth_bold;
} FontSet;

static void handle_sig(int sig) {
    (void)sig;
    g_running = 0;
}

static uint64_t now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000ULL + (uint64_t)(ts.tv_nsec / 1000000L);
}

static void trim_crlf(char *s) {
    size_t len = strlen(s);
    while (len > 0 && (s[len - 1] == '\n' || s[len - 1] == '\r' || s[len - 1] == ' ')) {
        s[--len] = '\0';
    }
}

/* ---------- Fonts (FreeType -> Cairo, crisp TV legibility) ---------- */

static FT_Face try_load_ft_face(FT_Library lib, const char *const *paths, bool *out_is_bold_file) {
    for (int i = 0; paths[i] != NULL; i++) {
        if (access(paths[i], R_OK) == 0) {
            FT_Face face = NULL;
            if (FT_New_Face(lib, paths[i], 0, &face) == 0) {
                if (out_is_bold_file) {
                    *out_is_bold_file = (strstr(paths[i], "Bold") != NULL);
                }
                return face;
            }
        }
    }
    return NULL;
}

static void fonts_init(FontSet *fs) {
    memset(fs, 0, sizeof(*fs));
    if (FT_Init_FreeType(&fs->ft_lib) != 0) {
        return;
    }

    /* Prefer solid Arial over thin NotoSans-Regular on TV displays */
    static const char *const bold_paths[] = {
        "/usr/share/fonts/ttf-dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/LiberationSans-Bold.ttf",
        "/usr/share/kodi/addons/skin.estuary/fonts/NotoSans-Bold.ttf",
        "/usr/share/kodi/media/Fonts/arial.ttf",
        "/usr/share/fonts/ttf-dejavu/DejaVuSans.ttf",
        NULL
    };
    static const char *const reg_paths[] = {
        "/usr/share/fonts/ttf-dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/LiberationSans-Regular.ttf",
        "/usr/share/kodi/media/Fonts/arial.ttf",
        "/usr/share/kodi/addons/skin.estuary/fonts/NotoSans-Regular.ttf",
        "/usr/share/fonts/ttf-dejavu/DejaVuSans-Bold.ttf",
        NULL
    };

    bool bold_is_native = false;
    fs->ft_bold = try_load_ft_face(fs->ft_lib, bold_paths, &bold_is_native);
    fs->ft_regular = try_load_ft_face(fs->ft_lib, reg_paths, NULL);
    fs->synth_bold = !bold_is_native;

    if (fs->ft_bold) {
        fs->face_bold = cairo_ft_font_face_create_for_ft_face(fs->ft_bold, 0);
    }
    if (fs->ft_regular) {
        fs->face_regular = cairo_ft_font_face_create_for_ft_face(fs->ft_regular, 0);
    }
}

static void fonts_cleanup(FontSet *fs) {
    if (fs->face_bold) cairo_font_face_destroy(fs->face_bold);
    if (fs->face_regular) cairo_font_face_destroy(fs->face_regular);
    if (fs->ft_bold) FT_Done_Face(fs->ft_bold);
    if (fs->ft_regular) FT_Done_Face(fs->ft_regular);
    if (fs->ft_lib) FT_Done_FreeType(fs->ft_lib);
    memset(fs, 0, sizeof(*fs));
}

static void set_font(cairo_t *cr, const FontSet *fs, bool bold, double size) {
    cairo_font_face_t *face = bold ? (fs->face_bold ? fs->face_bold : fs->face_regular)
                                   : (fs->face_regular ? fs->face_regular : fs->face_bold);
    if (face) {
        cairo_set_font_face(cr, face);
    } else {
        cairo_select_font_face(cr, "Sans", CAIRO_FONT_SLANT_NORMAL,
                               bold ? CAIRO_FONT_WEIGHT_BOLD : CAIRO_FONT_WEIGHT_NORMAL);
    }
    cairo_set_font_size(cr, size);
}

/* ---------- PNG loading (Cairo built-in or direct libpng fallback) ---------- */

static cairo_surface_t *load_png_surface(const char *path) {
    if (access(path, R_OK) != 0) return NULL;

#ifdef CAIRO_HAS_PNG_FUNCTIONS
    cairo_surface_t *surf = cairo_image_surface_create_from_png(path);
    if (cairo_surface_status(surf) != CAIRO_STATUS_SUCCESS) {
        cairo_surface_destroy(surf);
        return NULL;
    }
    return surf;
#else
    FILE *fp = fopen(path, "rb");
    if (!fp) return NULL;

    png_structp png = png_create_read_struct(PNG_LIBPNG_VER_STRING, NULL, NULL, NULL);
    if (!png) {
        fclose(fp);
        return NULL;
    }
    png_infop info = png_create_info_struct(png);
    if (!info || setjmp(png_jmpbuf(png))) {
        png_destroy_read_struct(&png, &info, NULL);
        fclose(fp);
        return NULL;
    }

    png_init_io(png, fp);
    png_read_info(png, info);

    png_uint_32 w = png_get_image_width(png, info);
    png_uint_32 h = png_get_image_height(png, info);
    png_byte color_type = png_get_color_type(png, info);
    png_byte bit_depth = png_get_bit_depth(png, info);

    if (bit_depth == 16) png_set_strip_16(png);
    if (color_type == PNG_COLOR_TYPE_PALETTE) png_set_palette_to_rgb(png);
    if (color_type == PNG_COLOR_TYPE_GRAY && bit_depth < 8) png_set_expand_gray_1_2_4_to_8(png);
    if (png_get_valid(png, info, PNG_INFO_tRNS)) png_set_tRNS_to_alpha(png);
    if (color_type == PNG_COLOR_TYPE_RGB || color_type == PNG_COLOR_TYPE_GRAY ||
        color_type == PNG_COLOR_TYPE_PALETTE) {
        png_set_filler(png, 0xFF, PNG_FILLER_AFTER);
    }
    if (color_type == PNG_COLOR_TYPE_GRAY || color_type == PNG_COLOR_TYPE_GRAY_ALPHA) {
        png_set_gray_to_rgb(png);
    }
    png_set_bgr(png);
    png_read_update_info(png, info);

    cairo_surface_t *surf = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, (int)w, (int)h);
    if (cairo_surface_status(surf) != CAIRO_STATUS_SUCCESS) {
        cairo_surface_destroy(surf);
        png_destroy_read_struct(&png, &info, NULL);
        fclose(fp);
        return NULL;
    }

    unsigned char *data = cairo_image_surface_get_data(surf);
    int stride = cairo_image_surface_get_stride(surf);
    png_bytep *rows = calloc(h, sizeof(png_bytep));
    if (!rows) {
        cairo_surface_destroy(surf);
        png_destroy_read_struct(&png, &info, NULL);
        fclose(fp);
        return NULL;
    }
    for (png_uint_32 y = 0; y < h; y++) {
        rows[y] = data + y * (size_t)stride;
    }
    png_read_image(png, rows);

    for (png_uint_32 y = 0; y < h; y++) {
        uint8_t *p = rows[y];
        for (png_uint_32 x = 0; x < w; x++, p += 4) {
            uint8_t a = p[3];
            if (a != 255) {
                p[0] = (uint8_t)((p[0] * a + 127) / 255);
                p[1] = (uint8_t)((p[1] * a + 127) / 255);
                p[2] = (uint8_t)((p[2] * a + 127) / 255);
            }
        }
    }

    free(rows);
    cairo_surface_mark_dirty(surf);
    png_destroy_read_struct(&png, &info, NULL);
    fclose(fp);
    return surf;
#endif
}

/* ---------- DRM/KMS dumb buffers (ARGB8888 for Meson6 OSD1) ---------- */

static int try_open_drm_card(const char *path, bool require_meson, DrmDisplay *d) {
    int fd = open(path, O_RDWR | O_CLOEXEC);
    if (fd < 0) return -1;

    if (require_meson) {
        drmVersionPtr v = drmGetVersion(fd);
        bool is_meson = v && v->name && strcmp(v->name, "meson") == 0;
        drmFreeVersion(v);
        if (!is_meson) {
            close(fd);
            return -1;
        }
    }

    uint64_t has_dumb = 0;
    if (drmGetCap(fd, DRM_CAP_DUMB_BUFFER, &has_dumb) < 0 || !has_dumb) {
        close(fd);
        return -1;
    }

    drmModeResPtr res = drmModeGetResources(fd);
    if (!res || res->count_connectors == 0 || res->count_crtcs == 0) {
        if (res) drmModeFreeResources(res);
        close(fd);
        return -1;
    }

    drmModeConnectorPtr conn = NULL;
    for (int i = 0; i < res->count_connectors; i++) {
        drmModeConnectorPtr c = drmModeGetConnector(fd, res->connectors[i]);
        if (c && c->connection == DRM_MODE_CONNECTED && c->count_modes > 0) {
            conn = c;
            break;
        }
        if (c) drmModeFreeConnector(c);
    }

    if (!conn) {
        drmModeFreeResources(res);
        close(fd);
        return -1;
    }

    uint32_t crtc_id = 0;
    if (conn->encoder_id) {
        drmModeEncoderPtr enc = drmModeGetEncoder(fd, conn->encoder_id);
        if (enc) {
            crtc_id = enc->crtc_id;
            drmModeFreeEncoder(enc);
        }
    }
    if (!crtc_id) {
        for (int i = 0; i < conn->count_encoders && !crtc_id; i++) {
            drmModeEncoderPtr enc = drmModeGetEncoder(fd, conn->encoders[i]);
            if (!enc) continue;
            for (int j = 0; j < res->count_crtcs; j++) {
                if (enc->possible_crtcs & (1u << j)) {
                    crtc_id = res->crtcs[j];
                    break;
                }
            }
            drmModeFreeEncoder(enc);
        }
    }

    if (!crtc_id) {
        drmModeFreeConnector(conn);
        drmModeFreeResources(res);
        close(fd);
        return -1;
    }

    drmModeCrtcPtr saved = drmModeGetCrtc(fd, crtc_id);
    drmModeModeInfo chosen = conn->modes[0];
    bool mode_picked = false;

    if (saved && saved->mode_valid) {
        chosen = saved->mode;
        mode_picked = true;
    }
    if (!mode_picked) {
        for (int i = 0; i < conn->count_modes; i++) {
            if (conn->modes[i].type & DRM_MODE_TYPE_PREFERRED) {
                chosen = conn->modes[i];
                break;
            }
        }
    }

    d->fd = fd;
    snprintf(d->dev_path, sizeof(d->dev_path), "%s", path);
    d->conn_id = conn->connector_id;
    d->crtc_id = crtc_id;
    d->mode = chosen;
    d->saved_crtc = saved;
    d->use_page_flip = true;

    int card_idx;
    const char *type_name = drmModeGetConnectorTypeName(conn->connector_type);
    if (type_name && sscanf(path, "/dev/dri/card%d", &card_idx) == 1)
        snprintf(d->status_path, sizeof(d->status_path),
                 "/sys/class/drm/card%d-%s-%u/status",
                 card_idx, type_name, conn->connector_type_id);

    drmModeFreeConnector(conn);
    drmModeFreeResources(res);
    return 0;
}

static int dumb_buf_create(int fd, uint32_t w, uint32_t h, DumbBuf *b) {
    memset(b, 0, sizeof(*b));
    b->width = w;
    b->height = h;

    struct drm_mode_create_dumb cd = {
        .width = w,
        .height = h,
        .bpp = 32
    };
    if (drmIoctl(fd, DRM_IOCTL_MODE_CREATE_DUMB, &cd) < 0) {
        perror("DRM_IOCTL_MODE_CREATE_DUMB");
        return -1;
    }

    b->handle = cd.handle;
    b->pitch = cd.pitch;
    b->size = cd.size;

    uint32_t handles[4] = { b->handle, 0, 0, 0 };
    uint32_t pitches[4] = { b->pitch, 0, 0, 0 };
    uint32_t offsets[4] = { 0, 0, 0, 0 };

    if (drmModeAddFB2(fd, w, h, DRM_FORMAT_ARGB8888, handles, pitches, offsets, &b->fb_id, 0) != 0) {
        if (drmModeAddFB2(fd, w, h, DRM_FORMAT_XRGB8888, handles, pitches, offsets, &b->fb_id, 0) != 0) {
            perror("drmModeAddFB2");
            goto err_destroy;
        }
    }

    struct drm_mode_map_dumb md = { .handle = b->handle };
    if (drmIoctl(fd, DRM_IOCTL_MODE_MAP_DUMB, &md) < 0) {
        perror("DRM_IOCTL_MODE_MAP_DUMB");
        goto err_fb;
    }

    b->map = mmap(NULL, b->size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, md.offset);
    if (b->map == MAP_FAILED) {
        b->map = NULL;
        perror("mmap dumb buffer");
        goto err_fb;
    }

    memset(b->map, 0, b->size);
    b->surface = cairo_image_surface_create_for_data(
        b->map, CAIRO_FORMAT_ARGB32, (int)w, (int)h, (int)b->pitch);
    if (cairo_surface_status(b->surface) != CAIRO_STATUS_SUCCESS) {
        fprintf(stderr, "cairo_image_surface_create_for_data failed\n");
        goto err_unmap;
    }

    return 0;

err_unmap:
    if (b->surface) {
        cairo_surface_destroy(b->surface);
        b->surface = NULL;
    }
    if (b->map) {
        munmap(b->map, b->size);
        b->map = NULL;
    }
err_fb:
    if (b->fb_id) {
        drmModeRmFB(fd, b->fb_id);
        b->fb_id = 0;
    }
err_destroy:
    if (b->handle) {
        struct drm_mode_destroy_dumb dd = { .handle = b->handle };
        drmIoctl(fd, DRM_IOCTL_MODE_DESTROY_DUMB, &dd);
        b->handle = 0;
    }
    return -1;
}

static void dumb_buf_destroy(int fd, DumbBuf *b) {
    if (b->surface) {
        cairo_surface_destroy(b->surface);
        b->surface = NULL;
    }
    if (b->map) {
        munmap(b->map, b->size);
        b->map = NULL;
    }
    if (b->fb_id) {
        drmModeRmFB(fd, b->fb_id);
        b->fb_id = 0;
    }
    if (b->handle) {
        struct drm_mode_destroy_dumb dd = { .handle = b->handle };
        drmIoctl(fd, DRM_IOCTL_MODE_DESTROY_DUMB, &dd);
        b->handle = 0;
    }
}

static int drm_display_init(DrmDisplay *d, const char *forced_card) {
    memset(d, 0, sizeof(*d));
    d->fd = -1;

    if (forced_card) {
        if (try_open_drm_card(forced_card, false, d) != 0) {
            fprintf(stderr, "Nie udalo sie otworzyc wyjscia HDMI na %s\n", forced_card);
            return -1;
        }
    } else {
        char path[32];
        bool found = false;
        for (int pass = 0; pass < 2 && !found; pass++) {
            bool require_meson = (pass == 0);
            for (int i = 0; i < 8; i++) {
                snprintf(path, sizeof(path), "/dev/dri/card%d", i);
                if (try_open_drm_card(path, require_meson, d) == 0) {
                    found = true;
                    break;
                }
            }
        }
        if (!found) {
            fprintf(stderr, "Brak aktywnego zlacza DRM/HDMI w /dev/dri/card*\n");
            return -1;
        }
    }

    for (int i = 0; i < 2; i++) {
        if (dumb_buf_create(d->fd, d->mode.hdisplay, d->mode.vdisplay, &d->bufs[i]) != 0) {
            for (int j = 0; j < i; j++) dumb_buf_destroy(d->fd, &d->bufs[j]);
            if (d->saved_crtc) drmModeFreeCrtc(d->saved_crtc);
            close(d->fd);
            d->fd = -1;
            return -1;
        }
    }

    fprintf(stderr, "hdmi-launcher: %s crtc=%u conn=%u %ux%u@%uHz\n",
            d->dev_path, d->crtc_id, d->conn_id,
            d->mode.hdisplay, d->mode.vdisplay, d->mode.vrefresh);
    return 0;
}

/*
 * HDMI_BROADCAST_RGB=auto|full|limited (from /etc/config/hdmi-ui) sets the
 * connector property "Broadcast RGB" before the first mode set. The value
 * stays in the connector state, so Kodi and Enigma2 keep it as well. "auto"
 * gives limited range (16-235) for CEA modes such as 1080p50, which looks
 * washed out on TVs that expect full range and ignore the AVI InfoFrame.
 *
 * Needs DRM master like the mode set, so it is retried together with it.
 * Returns false only while another client still holds the device.
 */
static bool drm_set_broadcast_rgb(DrmDisplay *d) {
    const char *want = getenv("HDMI_BROADCAST_RGB");
    const char *name;

    if (!want || !*want)
        return true;
    if (!strcmp(want, "full"))
        name = "Full";
    else if (!strcmp(want, "limited"))
        name = "Limited 16:235";
    else if (!strcmp(want, "auto"))
        name = "Automatic";
    else {
        fprintf(stderr, "hdmi-launcher: unknown HDMI_BROADCAST_RGB=%s\n", want);
        return true;
    }

    drmModeObjectPropertiesPtr props =
        drmModeObjectGetProperties(d->fd, d->conn_id, DRM_MODE_OBJECT_CONNECTOR);
    if (!props)
        return true;
    bool found = false, done = true;
    for (uint32_t i = 0; i < props->count_props && !found; i++) {
        drmModePropertyPtr prop = drmModeGetProperty(d->fd, props->props[i]);
        if (!prop)
            continue;
        if (!strcmp(prop->name, "Broadcast RGB") &&
            drm_property_type_is(prop, DRM_MODE_PROP_ENUM)) {
            found = true;
            for (int e = 0; e < prop->count_enums; e++) {
                if (strcmp(prop->enums[e].name, name))
                    continue;
                if (drmModeConnectorSetProperty(d->fd, d->conn_id, prop->prop_id,
                                                prop->enums[e].value)) {
                    if (errno == EACCES || errno == EBUSY)
                        done = false;
                    else
                        perror("hdmi-launcher: Broadcast RGB");
                } else
                    fprintf(stderr, "hdmi-launcher: Broadcast RGB = %s\n", name);
                break;
            }
        }
        drmModeFreeProperty(prop);
    }
    drmModeFreeObjectProperties(props);
    if (!found)
        fprintf(stderr, "hdmi-launcher: connector has no Broadcast RGB property\n");
    return done;
}

static void on_page_flip(int fd, unsigned int frame, unsigned int sec,
                         unsigned int usec, void *data) {
    (void)fd;
    (void)frame;
    (void)sec;
    (void)usec;
    bool *done = (bool *)data;
    *done = true;
}

static int drm_display_present(DrmDisplay *d, int buf_idx) {
    DumbBuf *fb = &d->bufs[buf_idx];
    cairo_surface_flush(fb->surface);

    if (!d->mode_set) {
        int rc = -1;
        bool rgb_done = false;
        for (int attempt = 0; attempt < 20 && g_running; attempt++) {
            if (!rgb_done)
                rgb_done = drm_set_broadcast_rgb(d);
            rc = drmModeSetCrtc(d->fd, d->crtc_id, fb->fb_id, 0, 0,
                                &d->conn_id, 1, &d->mode);
            if (rc == 0) break;
            if (errno != EACCES && errno != EBUSY) break;
            usleep(250000);
        }
        if (rc != 0) {
            perror("drmModeSetCrtc");
            return -1;
        }
        d->mode_set = true;
        d->front = buf_idx;
        return 0;
    }

    if (d->use_page_flip) {
        bool flip_done = false;
        int rc = drmModePageFlip(d->fd, d->crtc_id, fb->fb_id,
                                 DRM_MODE_PAGE_FLIP_EVENT, &flip_done);
        if (rc == 0) {
            struct pollfd pfd = { .fd = d->fd, .events = POLLIN };
            drmEventContext evctx;
            memset(&evctx, 0, sizeof(evctx));
            evctx.version = 2;
            evctx.page_flip_handler = on_page_flip;

            while (!flip_done && g_running) {
                int pr = poll(&pfd, 1, 200);
                if (pr > 0 && (pfd.revents & POLLIN)) {
                    drmHandleEvent(d->fd, &evctx);
                } else if (pr == 0) {
                    break;
                } else if (errno != EINTR) {
                    break;
                }
            }
            d->front = buf_idx;
            return 0;
        }
        d->use_page_flip = false;
    }

    if (drmModeSetCrtc(d->fd, d->crtc_id, fb->fb_id, 0, 0,
                       &d->conn_id, 1, &d->mode) != 0) {
        perror("drmModeSetCrtc fallback");
        return -1;
    }
    d->front = buf_idx;
    return 0;
}

/*
 * Connector status as the kernel last saw it (hot plug interrupt); reading
 * it from sysfs does not probe the connector or read the EDID again.
 */
static bool drm_connector_connected(const DrmDisplay *d) {
    char buf[32] = "";

    if (!d->status_path[0])
        return true;
    FILE *f = fopen(d->status_path, "r");
    if (!f)
        return true;
    if (!fgets(buf, sizeof(buf), f))
        buf[0] = '\0';
    fclose(f);
    return strncmp(buf, "disconnected", 12) != 0;
}

/*
 * With the TV unplugged (or off, for TVs that drop hot plug in standby) a
 * running CRTC keeps the HDMI PLL, the encoder and OSD scanout going for
 * nothing. Turn the CRTC off (and skip restoring the saved CRTC on exit).
 */
static void drm_output_off(DrmDisplay *d) {
    if (drmModeSetCrtc(d->fd, d->crtc_id, 0, 0, 0, NULL, 0, NULL) != 0) {
        perror("hdmi-launcher: output off");
        return;
    }
    d->output_off = true;
    d->mode_set = false;
    fprintf(stderr, "hdmi-launcher: HDMI disconnected, output off\n");
}

static void drm_display_cleanup(DrmDisplay *d) {
    if (d->fd < 0) return;

    if (d->mode_set && d->saved_crtc && d->saved_crtc->buffer_id) {
        drmModeSetCrtc(d->fd, d->saved_crtc->crtc_id, d->saved_crtc->buffer_id,
                       d->saved_crtc->x, d->saved_crtc->y,
                       &d->conn_id, 1, &d->saved_crtc->mode);
    }
    for (int i = 0; i < 2; i++) {
        dumb_buf_destroy(d->fd, &d->bufs[i]);
    }
    if (d->saved_crtc) {
        drmModeFreeCrtc(d->saved_crtc);
        d->saved_crtc = NULL;
    }
    drmDropMaster(d->fd);
    close(d->fd);
    d->fd = -1;
}

/* ---------- Native Linux HDMI-CEC (/dev/cec0, Sony BRAVIA compatible) ---------- */

static void cec_send_active_source(CecClient *c) {
    if (c->fd < 0 || c->log_addr >= 0x0F || c->phys_addr == CEC_PHYS_ADDR_INVALID) return;
    struct cec_msg tx;
    memset(&tx, 0, sizeof(tx));
    tx.msg[0] = (uint8_t)((c->log_addr << 4) | 0x0F);
    tx.msg[1] = CEC_MSG_ACTIVE_SOURCE;
    tx.msg[2] = (uint8_t)(c->phys_addr >> 8);
    tx.msg[3] = (uint8_t)(c->phys_addr & 0xFF);
    tx.len = 4;
    (void)ioctl(c->fd, CEC_TRANSMIT, &tx);
}

static void cec_send_power_on(CecClient *c, uint8_t dest) {
    if (c->fd < 0 || c->log_addr >= 0x0F) return;
    struct cec_msg tx;
    memset(&tx, 0, sizeof(tx));
    tx.msg[0] = (uint8_t)((c->log_addr << 4) | (dest & 0x0F));
    tx.msg[1] = CEC_MSG_REPORT_POWER_STATUS;
    tx.msg[2] = CEC_OP_POWER_STATUS_ON;
    tx.len = 3;
    (void)ioctl(c->fd, CEC_TRANSMIT, &tx);
}

static const char *cec_launcher_osd_name(void) {
    static const char *osd = NULL;
    if (osd) return osd;
    osd = "OpenWrt";
    char dt_model[128] = { 0 };
    FILE *fm = fopen("/proc/device-tree/model", "r");
    if (fm) {
        size_t mn = fread(dt_model, 1, sizeof(dt_model) - 1, fm);
        dt_model[mn] = '\0';
        fclose(fm);
        if (strstr(dt_model, "WeTek")) osd = "WeTek Play";
        else if (strstr(dt_model, "Raspberry Pi")) osd = "Raspberry Pi";
    }
    return osd;
}

/* Tell the TV our OSD name directly so it refreshes the label it cached
 * while Enigma2/Kodi owned the adapter. */
static void cec_send_osd_name(CecClient *c) {
    if (c->fd < 0 || c->log_addr >= 0x0F) return;
    const char *osd = cec_launcher_osd_name();
    struct cec_msg tx;
    memset(&tx, 0, sizeof(tx));
    tx.msg[0] = (uint8_t)((c->log_addr << 4) | CEC_LOG_ADDR_TV);
    tx.msg[1] = CEC_MSG_SET_OSD_NAME;
    size_t n = strlen(osd);
    if (n > 14) n = 14;
    memcpy(&tx.msg[2], osd, n);
    tx.len = (uint32_t)(2 + n);
    (void)ioctl(c->fd, CEC_TRANSMIT, &tx);
}

static void cec_claim_playback_addr(CecClient *c, bool force_reclaim) {
    if (c->fd < 0) return;

    const char *osd = cec_launcher_osd_name();
    struct cec_log_addrs la;
    memset(&la, 0, sizeof(la));
    if (ioctl(c->fd, CEC_ADAP_G_LOG_ADDRS, &la) != 0) {
        return;
    }

    /* /dev/cec0 keeps the LA and osd_name left by Enigma2/Kodi after they exit:
     * reuse the allocation only when it is really ours (PLAYBACK + our name). */
    bool ours = la.num_log_addrs > 0 &&
                la.primary_device_type[0] == CEC_OP_PRIM_DEVTYPE_PLAYBACK &&
                strncmp(la.osd_name, osd, sizeof(la.osd_name)) == 0;

    if (ours && la.log_addr[0] != CEC_LOG_ADDR_INVALID) {
        c->log_addr = la.log_addr[0];
        return;
    }

    if (la.num_log_addrs > 0 && ours && !force_reclaim) {
        return;
    }

    if (la.num_log_addrs > 0) {
        /* Clear foreign or failed/unregistered allocation before retrying */
        struct cec_log_addrs clear_la;
        memset(&clear_la, 0, sizeof(clear_la));
        (void)ioctl(c->fd, CEC_ADAP_S_LOG_ADDRS, &clear_la);
    }

    memset(&la, 0, sizeof(la));
    la.cec_version = CEC_OP_CEC_VERSION_1_4;
    la.num_log_addrs = 1;
    la.vendor_id = CEC_VENDOR_ID_NONE;
    la.flags = CEC_LOG_ADDRS_FL_ALLOW_UNREG_FALLBACK | CEC_LOG_ADDRS_FL_ALLOW_RC_PASSTHRU;
    snprintf(la.osd_name, sizeof(la.osd_name), "%s", osd);
    la.primary_device_type[0] = CEC_OP_PRIM_DEVTYPE_PLAYBACK;
    la.log_addr_type[0] = CEC_LOG_ADDR_TYPE_PLAYBACK;
    la.all_device_types[0] = CEC_OP_ALL_DEVTYPE_PLAYBACK;

    if (ioctl(c->fd, CEC_ADAP_S_LOG_ADDRS, &la) < 0) {
        if (errno != EBUSY) {
            perror("CEC_ADAP_S_LOG_ADDRS");
        }
        return;
    }

    memset(&la, 0, sizeof(la));
    if (ioctl(c->fd, CEC_ADAP_G_LOG_ADDRS, &la) == 0 && la.num_log_addrs > 0) {
        c->log_addr = la.log_addr[0];
    }
}

static void cec_init(CecClient *c) {
    memset(c, 0, sizeof(*c));
    c->fd = -1;
    c->phys_addr = CEC_PHYS_ADDR_INVALID;
    c->log_addr = CEC_LOG_ADDR_INVALID;

    /* Open blocking first so CEC_ADAP_S_LOG_ADDRS finishes claiming synchronously */
    int fd = open("/dev/cec0", O_RDWR | O_CLOEXEC);
    if (fd < 0) {
        return;
    }

    uint32_t mode = CEC_MODE_INITIATOR | CEC_MODE_FOLLOWER;
    if (ioctl(fd, CEC_S_MODE, &mode) < 0) {
        mode = CEC_MODE_FOLLOWER;
        if (ioctl(fd, CEC_S_MODE, &mode) < 0) {
            perror("CEC_S_MODE");
            close(fd);
            return;
        }
    }

    c->fd = fd;

    uint16_t pa = CEC_PHYS_ADDR_INVALID;
    if (ioctl(fd, CEC_ADAP_G_PHYS_ADDR, &pa) == 0) {
        c->phys_addr = pa;
    }

    cec_claim_playback_addr(c, true);

    if (ioctl(fd, CEC_ADAP_G_PHYS_ADDR, &pa) == 0) {
        c->phys_addr = pa;
    }

    /* Switch to non-blocking for main poll() loop and drain initial events */
    int fl = fcntl(fd, F_GETFL, 0);
    if (fl >= 0) {
        (void)fcntl(fd, F_SETFL, fl | O_NONBLOCK);
    }
    struct cec_event ev;
    while (ioctl(fd, CEC_DQEVENT, &ev) == 0) {
        /* drain initial state event */
    }

    /* Sony BRAVIA requires Active Source announcement before forwarding remote keys */
    cec_send_active_source(c);
    cec_send_osd_name(c);

    fprintf(stderr, "hdmi-launcher: cec /dev/cec0 phys=%x.%x.%x.%x log=%u\n",
            (c->phys_addr >> 12) & 0xF, (c->phys_addr >> 8) & 0xF,
            (c->phys_addr >> 4) & 0xF, c->phys_addr & 0xF, c->log_addr);
}

static void cec_drain_events(CecClient *c) {
    if (c->fd < 0) return;
    struct cec_event ev;
    while (ioctl(c->fd, CEC_DQEVENT, &ev) == 0) {
        if (ev.event == CEC_EVENT_STATE_CHANGE) {
            uint8_t prev_log = c->log_addr;
            c->phys_addr = ev.state_change.phys_addr;
            c->log_addr = CEC_LOG_ADDR_INVALID;
            struct cec_log_addrs la;
            memset(&la, 0, sizeof(la));
            if (ioctl(c->fd, CEC_ADAP_G_LOG_ADDRS, &la) == 0 && la.num_log_addrs > 0) {
                c->log_addr = la.log_addr[0];
            }
            if (c->phys_addr != CEC_PHYS_ADDR_INVALID &&
                c->log_addr != CEC_LOG_ADDR_INVALID) {
                if (prev_log != c->log_addr) {
                    fprintf(stderr, "hdmi-launcher: cec ready phys=%x.%x.%x.%x log=%u\n",
                            (c->phys_addr >> 12) & 0xF, (c->phys_addr >> 8) & 0xF,
                            (c->phys_addr >> 4) & 0xF, c->phys_addr & 0xF, c->log_addr);
                    cec_send_osd_name(c);
                }
                cec_send_active_source(c);
            }
        }
    }
}

static void cec_cleanup(CecClient *c) {
    if (c->fd >= 0) {
        close(c->fd);
        c->fd = -1;
    }
}

static int cec_map_ui_cmd(uint8_t cmd) {
    switch (cmd) {
    case CEC_OP_UI_CMD_LEFT:
        return ACT_LEFT;
    case CEC_OP_UI_CMD_RIGHT:
        return ACT_RIGHT;
    case CEC_OP_UI_CMD_UP:
        return ACT_UP;
    case CEC_OP_UI_CMD_DOWN:
        return ACT_DOWN;
    case CEC_OP_UI_CMD_SELECT:
    case CEC_OP_UI_CMD_ENTER:
        return ACT_OK;
    case CEC_OP_UI_CMD_BACK:
    case CEC_OP_UI_CMD_DEVICE_ROOT_MENU:
    case CEC_OP_UI_CMD_CONTENTS_MENU:
        return ACT_BACK;
    case CEC_OP_UI_CMD_PLAY:
    case CEC_OP_UI_CMD_F3_GREEN:
    case CEC_OP_UI_CMD_F1_BLUE:
        return ACT_REFRESH;
    case CEC_OP_UI_CMD_F4_YELLOW:
        return ACT_TOGGLE_LANG;
    case CEC_OP_UI_CMD_NUMBER_1:
        return ACT_TILE_1;
    case CEC_OP_UI_CMD_NUMBER_2:
        return ACT_TILE_2;
    case CEC_OP_UI_CMD_NUMBER_3:
        return ACT_TILE_3;
    case CEC_OP_UI_CMD_NUMBER_4:
        return ACT_TILE_4;
    case CEC_OP_UI_CMD_NUMBER_5:
        return ACT_TILE_5;
    case CEC_OP_UI_CMD_NUMBER_6:
        return ACT_TILE_6;
    default:
        return ACT_NONE;
    }
}

static int cec_read_action(CecClient *c) {
    if (c->fd < 0) return ACT_NONE;

    int action = ACT_NONE;
    struct cec_msg rx;
    while (true) {
        memset(&rx, 0, sizeof(rx));
        if (ioctl(c->fd, CEC_RECEIVE, &rx) < 0) {
            break;
        }
        if (rx.len < 2) continue;

        uint8_t src = (uint8_t)(rx.msg[0] >> 4);
        uint8_t opcode = rx.msg[1];

        if (opcode == CEC_MSG_USER_CONTROL_PRESSED && rx.len >= 3) {
            uint8_t ui_cmd = rx.msg[2];
            fprintf(stderr, "hdmi-launcher: cec ui_cmd=0x%02x\n", ui_cmd);
            int mapped = cec_map_ui_cmd(ui_cmd);
            if (mapped != ACT_NONE) {
                action = mapped;
                break;
            }
        } else if (opcode == CEC_MSG_REQUEST_ACTIVE_SOURCE) {
            cec_send_active_source(c);
        } else if (opcode == CEC_MSG_SET_STREAM_PATH && rx.len >= 4) {
            uint16_t target_pa = (uint16_t)(((uint16_t)rx.msg[2] << 8) | rx.msg[3]);
            if (target_pa == c->phys_addr) {
                cec_send_active_source(c);
            }
        } else if (opcode == CEC_MSG_GIVE_DEVICE_POWER_STATUS) {
            cec_send_power_on(c, src);
        }
    }
    return action;
}

/* ---------- Input (/dev/input/event* via evdev: IR + USB KB) ---------- */

static bool input_has_event_num(const InputSet *is, int num) {
    for (int i = 0; i < is->count; i++) {
        if (is->devs[i].event_num == num) return true;
    }
    return false;
}

static void input_scan(InputSet *is) {
    DIR *dir = opendir("/dev/input");
    if (!dir) return;

    struct dirent *de;
    while ((de = readdir(dir)) != NULL && is->count < MAX_INPUT_DEVS) {
        if (strncmp(de->d_name, "event", 5) != 0) continue;
        char *end = NULL;
        long num = strtol(de->d_name + 5, &end, 10);
        if (!end || *end != '\0' || num < 0 || num > 255) continue;
        if (input_has_event_num(is, (int)num)) continue;

        char path[64];
        snprintf(path, sizeof(path), "/dev/input/event%ld", num);
        int fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
        if (fd < 0) continue;

        uint8_t ev_bits[(EV_MAX + 7) / 8];
        memset(ev_bits, 0, sizeof(ev_bits));
        if (ioctl(fd, EVIOCGBIT(0, sizeof(ev_bits)), ev_bits) < 0 ||
            !BIT_TEST(ev_bits, EV_KEY)) {
            close(fd);
            continue;
        }

        (void)ioctl(fd, EVIOCGRAB, 1);

        is->devs[is->count].fd = fd;
        is->devs[is->count].event_num = (int)num;
        is->count++;
    }
    closedir(dir);
}

static void input_remove_idx(InputSet *is, int idx) {
    if (idx < 0 || idx >= is->count) return;
    (void)ioctl(is->devs[idx].fd, EVIOCGRAB, 0);
    close(is->devs[idx].fd);
    for (int i = idx; i + 1 < is->count; i++) {
        is->devs[i] = is->devs[i + 1];
    }
    is->count--;
}

static void input_cleanup(InputSet *is) {
    for (int i = 0; i < is->count; i++) {
        (void)ioctl(is->devs[i].fd, EVIOCGRAB, 0);
        close(is->devs[i].fd);
    }
    is->count = 0;
}

static int evdev_map_key(uint16_t code) {
    switch (code) {
    case KEY_LEFT:
        return ACT_LEFT;
    case KEY_RIGHT:
        return ACT_RIGHT;
    case KEY_UP:
        return ACT_UP;
    case KEY_DOWN:
        return ACT_DOWN;
    case KEY_ENTER:
    case KEY_KPENTER:
    case KEY_OK:
    case KEY_SELECT:
    case KEY_SPACE:
        return ACT_OK;
    case KEY_ESC:
    case KEY_BACKSPACE:
    case KEY_BACK:
    case KEY_EXIT:
        return ACT_BACK;
    case KEY_R:
    case KEY_REFRESH:
        return ACT_REFRESH;
    case KEY_L:
        return ACT_TOGGLE_LANG;
    case KEY_1:
        return ACT_TILE_1;
    case KEY_2:
        return ACT_TILE_2;
    case KEY_3:
        return ACT_TILE_3;
    case KEY_4:
        return ACT_TILE_4;
    case KEY_5:
        return ACT_TILE_5;
    case KEY_6:
        return ACT_TILE_6;
    default:
        return ACT_NONE;
    }
}

/* ---------- OpenWrt telemetry (ubus, thermal, loadavg, meminfo) ---------- */

static bool parse_ubus_iface(const char *iface, bool *out_up, char *out_ip, size_t ip_len) {
    char cmd[128];
    snprintf(cmd, sizeof(cmd), "ubus call network.interface.%s status 2>/dev/null", iface);

    *out_up = false;
    if (ip_len > 0) out_ip[0] = '\0';

    FILE *fp = popen(cmd, "r");
    if (!fp) return false;

    char raw[4096];
    size_t n = fread(raw, 1, sizeof(raw) - 1, fp);
    raw[n] = '\0';
    int status = pclose(fp);
    if (n == 0 || status != 0) return false;

    struct json_object *root = json_tokener_parse(raw);
    if (!root) return false;

    struct json_object *j_up = NULL;
    if (json_object_object_get_ex(root, "up", &j_up)) {
        *out_up = json_object_get_boolean(j_up);
    }

    struct json_object *j_addrs = NULL;
    if (json_object_object_get_ex(root, "ipv4-address", &j_addrs) &&
        json_object_is_type(j_addrs, json_type_array) &&
        json_object_array_length(j_addrs) > 0) {
        struct json_object *first = json_object_array_get_idx(j_addrs, 0);
        struct json_object *j_addr = NULL;
        if (first && json_object_object_get_ex(first, "address", &j_addr)) {
            const char *s = json_object_get_string(j_addr);
            if (s && s[0]) snprintf(out_ip, ip_len, "%s", s);
        }
    }

    json_object_put(root);
    return true;
}

static void update_system_stats(SystemStats *st) {
    if (gethostname(st->hostname, sizeof(st->hostname) - 1) != 0 || st->hostname[0] == '\0') {
        snprintf(st->hostname, sizeof(st->hostname), "OpenWrt");
    }
    st->hostname[sizeof(st->hostname) - 1] = '\0';

    st->has_wan = parse_ubus_iface("wan", &st->wan_up, st->wan_ip, sizeof(st->wan_ip));
    (void)parse_ubus_iface("lan", &st->lan_up, st->lan_ip, sizeof(st->lan_ip));

    st->has_temp = false;
    FILE *f_temp = fopen("/sys/class/thermal/thermal_zone0/temp", "r");
    if (f_temp) {
        int milli = 0;
        if (fscanf(f_temp, "%d", &milli) == 1) {
            st->temp_c = milli / 1000.0f;
            st->has_temp = true;
        }
        fclose(f_temp);
    }

    FILE *f_load = fopen("/proc/loadavg", "r");
    if (f_load) {
        if (fscanf(f_load, "%f", &st->load_1m) != 1) {
            st->load_1m = 0.0f;
        }
        fclose(f_load);
    }

    FILE *f_mem = fopen("/proc/meminfo", "r");
    if (f_mem) {
        char line[128];
        long mem_total = 0, mem_avail = 0, mem_free = 0;
        while (fgets(line, sizeof(line), f_mem)) {
            sscanf(line, "MemTotal: %ld kB", &mem_total);
            sscanf(line, "MemAvailable: %ld kB", &mem_avail);
            sscanf(line, "MemFree: %ld kB", &mem_free);
        }
        fclose(f_mem);
        if (mem_avail == 0) mem_avail = mem_free;
        st->ram_total_mb = (int)(mem_total / 1024);
        st->ram_used_mb = (int)((mem_total - mem_avail) / 1024);
    }

    time_t now = time(NULL);
    struct tm tm_now;
    if (localtime_r(&now, &tm_now)) {
        strftime(st->clock_str, sizeof(st->clock_str), "%H:%M", &tm_now);
    } else {
        snprintf(st->clock_str, sizeof(st->clock_str), "--:--");
    }
}

static UiLang load_lang(void) {
    FILE *fp = fopen(LANG_CONF_FILE, "r");
    if (!fp) return LANG_EN;
    char buf[32] = { 0 };
    if (fgets(buf, sizeof(buf), fp)) {
        trim_crlf(buf);
    }
    fclose(fp);
    if (strncmp(buf, "pl", 2) == 0 || strncmp(buf, "PL", 2) == 0) {
        return LANG_PL;
    }
    return LANG_EN;
}

static void save_lang(UiLang lang) {
    FILE *fp = fopen(LANG_CONF_FILE, "w");
    if (!fp) return;
    fprintf(fp, "%s\n", (lang == LANG_PL) ? "pl" : "en");
    fclose(fp);
}

static void write_next_session(const char *state_file, const char *session) {
    FILE *fp = fopen(state_file, "w");
    if (fp) {
        fprintf(fp, "%s\n", session);
        fclose(fp);
    }
}

static void read_and_clear_last_msg(char *buf, size_t len) {
    buf[0] = '\0';
    FILE *fp = fopen(LAST_MSG_FILE, "r");
    if (!fp) return;
    if (fgets(buf, (int)len, fp)) {
        trim_crlf(buf);
    }
    fclose(fp);
    unlink(LAST_MSG_FILE);
}

static cairo_surface_t *reload_rrd_surface(int chart_idx, int span_idx,
                                           char *err_buf, size_t err_len) {
    err_buf[0] = '\0';
    unlink(RRD_ERR_PATH);

    const char *chart = RRD_CHARTS[chart_idx % RRD_CHART_COUNT].id;
    const char *span = RRD_SPANS[span_idx % RRD_SPAN_COUNT].arg;

    char cmd[256];
    snprintf(cmd, sizeof(cmd), "%s %s %s %s 2>%s",
             RRD_SCRIPT, RRD_IMG_PATH, chart, span, RRD_ERR_PATH);
    int rc = system(cmd);

    if (rc != 0) {
        FILE *ef = fopen(RRD_ERR_PATH, "r");
        if (ef) {
            if (fgets(err_buf, (int)err_len, ef)) trim_crlf(err_buf);
            fclose(ef);
        }
        if (err_buf[0] == '\0') {
            snprintf(err_buf, err_len, "Generator RRD zwrocil blad (sprawdz rrdtool1 / collectd)");
        }
        return NULL;
    }

    cairo_surface_t *s = load_png_surface(RRD_IMG_PATH);
    if (!s) {
        snprintf(err_buf, err_len, "Nie udalo sie wczytac obrazu %s", RRD_IMG_PATH);
    }
    return s;
}

/* ---------- Cairo drawing helpers ---------- */

static void cairo_rounded_rect(cairo_t *cr, double x, double y, double w, double h, double r) {
    double pi = 3.14159265358979323846;
    cairo_new_sub_path(cr);
    cairo_arc(cr, x + w - r, y + r, r, -pi / 2.0, 0.0);
    cairo_arc(cr, x + w - r, y + h - r, r, 0.0, pi / 2.0);
    cairo_arc(cr, x + r, y + h - r, r, pi / 2.0, pi);
    cairo_arc(cr, x + r, y + r, r, pi, 3.0 * pi / 2.0);
    cairo_close_path(cr);
}

static void draw_text_aligned(cairo_t *cr, const FontSet *fs, bool bold, double size,
                              const char *text, double x, double y,
                              ColorRGB color, int align /* 0=left, 1=center, 2=right */) {
    if (!text || !text[0]) return;
    set_font(cr, fs, bold, size);
    cairo_text_extents_t ext;
    cairo_text_extents(cr, text, &ext);

    double draw_x = x;
    if (align == 1) {
        draw_x = x - (ext.width / 2.0 + ext.x_bearing);
    } else if (align == 2) {
        draw_x = x - (ext.width + ext.x_bearing);
    }

    cairo_set_source_rgb(cr, color.r, color.g, color.b);
    cairo_move_to(cr, draw_x, y);
    if (bold && fs->synth_bold) {
        /* Crisp synthetic bold when only non-Bold TTF (e.g. arial.ttf) is installed */
        cairo_text_path(cr, text);
        cairo_fill_preserve(cr);
        cairo_set_line_width(cr, size * 0.028);
        cairo_set_line_join(cr, CAIRO_LINE_JOIN_ROUND);
        cairo_stroke(cr);
    } else {
        cairo_show_text(cr, text);
    }
}

static void draw_tile_icon(cairo_t *cr, int icon_type, double cx, double cy, ColorRGB c) {
    cairo_save(cr);
    cairo_set_source_rgba(cr, c.r, c.g, c.b, 0.18);
    cairo_arc(cr, cx, cy, 54.0, 0.0, 2.0 * 3.14159265358979323846);
    cairo_fill(cr);

    cairo_set_source_rgb(cr, c.r, c.g, c.b);
    cairo_set_line_width(cr, 5.0);
    cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND);
    cairo_set_line_join(cr, CAIRO_LINE_JOIN_ROUND);

    if (icon_type == 0) {
        cairo_move_to(cr, cx - 16.0, cy - 24.0);
        cairo_line_to(cr, cx + 26.0, cy);
        cairo_line_to(cr, cx - 16.0, cy + 24.0);
        cairo_close_path(cr);
        cairo_fill(cr);
    } else if (icon_type == 1) {
        cairo_rounded_rect(cr, cx - 30.0, cy - 22.0, 60.0, 38.0, 6.0);
        cairo_stroke(cr);
        cairo_move_to(cr, cx - 16.0, cy + 26.0);
        cairo_line_to(cr, cx + 16.0, cy + 26.0);
        cairo_move_to(cr, cx, cy + 16.0);
        cairo_line_to(cr, cx, cy + 26.0);
        cairo_stroke(cr);
    } else {
        cairo_move_to(cr, cx - 30.0, cy + 22.0);
        cairo_line_to(cr, cx + 30.0, cy + 22.0);
        cairo_stroke(cr);

        cairo_move_to(cr, cx - 25.0, cy + 12.0);
        cairo_line_to(cr, cx - 8.0, cy - 5.0);
        cairo_line_to(cr, cx + 7.0, cy + 5.0);
        cairo_line_to(cr, cx + 26.0, cy - 20.0);
        cairo_stroke(cr);
    }
    cairo_restore(cr);
}

static void render_frame(DrmDisplay *d, const FontSet *fs, const SystemStats *st,
                         const MenuTile *tiles, int tile_count, int selected, UiLang lang,
                         bool show_rrd_modal, int rrd_chart_idx, int rrd_span_idx,
                         cairo_surface_t *rrd_surf,
                         const char *rrd_err, const char *toast_msg) {
    int back = 1 - d->front;
    DumbBuf *buf = &d->bufs[back];

    cairo_t *cr = cairo_create(buf->surface);
    cairo_scale(cr, (double)buf->width / LOGICAL_W, (double)buf->height / LOGICAL_H);

    cairo_font_options_t *fopt = cairo_font_options_create();
    cairo_font_options_set_antialias(fopt, CAIRO_ANTIALIAS_GRAY);
    cairo_font_options_set_hint_style(fopt, CAIRO_HINT_STYLE_FULL);
    cairo_set_font_options(cr, fopt);
    cairo_font_options_destroy(fopt);

    const bool pl = (lang == LANG_PL);
    const ColorRGB c_white = { 0.973, 0.980, 0.988 }; /* #F8FAFC */
    const ColorRGB c_light = { 0.886, 0.910, 0.941 }; /* #E2E8F0 - high contrast for TV */
    const ColorRGB c_sub   = { 0.796, 0.835, 0.882 }; /* #CBD5E1 */
    const ColorRGB c_cyan  = { 0.490, 0.827, 0.988 }; /* #7DD3FC - web URLs */
    const ColorRGB c_green = { 0.200, 0.839, 0.459 };
    const ColorRGB c_amber = { 0.984, 0.749, 0.141 };
    const ColorRGB c_red   = { 0.973, 0.443, 0.443 };

    const char *no_ip_str = pl ? "brak IP" : "no IP";
    const char *lan_ip_disp = st->lan_ip[0] ? st->lan_ip : no_ip_str;
    const char *wan_ip_disp = st->wan_ip[0] ? st->wan_ip : no_ip_str;
    const bool has_lan_ip = (st->lan_ip[0] != '\0');

    /* Full opaque background (alpha = 1.0 required for Meson6 ARGB8888) */
    cairo_set_operator(cr, CAIRO_OPERATOR_SOURCE);
    cairo_set_source_rgba(cr, 0.059, 0.090, 0.165, 1.0); /* #0F172A */
    cairo_paint(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

    /* Top status bar */
    cairo_set_source_rgb(cr, 0.118, 0.161, 0.231); /* #1E293B */
    cairo_rectangle(cr, 0.0, 0.0, LOGICAL_W, 96.0);
    cairo_fill(cr);

    cairo_set_source_rgb(cr, 0.278, 0.333, 0.412);
    cairo_rectangle(cr, 0.0, 96.0, LOGICAL_W, 2.0);
    cairo_fill(cr);

    /* Top bar: Left (Network) */
    char left_info[256];
    if (st->has_wan) {
        snprintf(left_info, sizeof(left_info), "WAN: %s (%s)   |   LAN: %s",
                 st->wan_up ? "ONLINE" : "OFFLINE", wan_ip_disp, lan_ip_disp);
    } else {
        snprintf(left_info, sizeof(left_info), "%s   |   LAN: %s (%s)",
                 st->hostname, st->lan_up ? "ONLINE" : "OFFLINE", lan_ip_disp);
    }

    bool net_ok = st->has_wan ? st->wan_up : st->lan_up;
    ColorRGB dot_c = net_ok ? c_green : c_red;
    cairo_set_source_rgb(cr, dot_c.r, dot_c.g, dot_c.b);
    cairo_arc(cr, 48.0, 48.0, 9.0, 0.0, 2.0 * 3.14159265358979323846);
    cairo_fill(cr);

    draw_text_aligned(cr, fs, true, 28.0, left_info, 72.0, 58.0, c_white, 0);

    /* Top bar: Right (SoC Temp, Load, RAM, Clock — all crisp & bright for TV) */
    double rx = LOGICAL_W - 44.0;
    draw_text_aligned(cr, fs, true, 30.0, st->clock_str, rx, 59.0, c_white, 2);
    rx -= 118.0;

    char ram_load[128];
    snprintf(ram_load, sizeof(ram_load), "Load: %.2f   |   RAM: %d / %d MB   |",
             st->load_1m, st->ram_used_mb, st->ram_total_mb);
    draw_text_aligned(cr, fs, true, 27.0, ram_load, rx, 58.0, c_light, 2);

    cairo_text_extents_t rl_ext;
    set_font(cr, fs, true, 27.0);
    cairo_text_extents(cr, ram_load, &rl_ext);
    rx -= (rl_ext.width + 36.0);

    char temp_str[64];
    ColorRGB temp_color = c_white;
    if (st->has_temp) {
        snprintf(temp_str, sizeof(temp_str), "SoC: %.1f \xC2\xB0""C   |", st->temp_c);
        if (st->temp_c >= 90.0f) temp_color = c_red;
        else if (st->temp_c >= 75.0f) temp_color = c_amber;
    } else {
        snprintf(temp_str, sizeof(temp_str), "SoC: n/a   |");
        temp_color = c_sub;
    }
    draw_text_aligned(cr, fs, true, 28.0, temp_str, rx, 58.0, temp_color, 2);

    if (show_rrd_modal) {
        cairo_rounded_rect(cr, 88.0, 122.0, 1744.0, 912.0, 18.0);
        cairo_set_source_rgb(cr, 0.118, 0.161, 0.231);
        cairo_fill(cr);

        cairo_rounded_rect(cr, 88.0, 122.0, 1744.0, 912.0, 18.0);
        cairo_set_source_rgb(cr, 0.278, 0.333, 0.412);
        cairo_set_line_width(cr, 2.0);
        cairo_stroke(cr);

        /* Tab bar for 6 RRD charts */
        double tab_x = 128.0;
        double tab_y = 144.0;
        double tab_w = 192.0;
        double tab_h = 54.0;
        double tab_gap = 16.0;
        for (int i = 0; i < RRD_CHART_COUNT; i++) {
            double tx = tab_x + i * (tab_w + tab_gap);
            bool active_tab = (i == rrd_chart_idx);
            cairo_rounded_rect(cr, tx, tab_y, tab_w, tab_h, 12.0);
            if (active_tab) {
                cairo_set_source_rgb(cr, 0.133, 0.773, 0.369); /* #22C55E */
            } else {
                cairo_set_source_rgb(cr, 0.082, 0.118, 0.184);
            }
            cairo_fill(cr);
            if (!active_tab) {
                cairo_rounded_rect(cr, tx, tab_y, tab_w, tab_h, 12.0);
                cairo_set_source_rgb(cr, 0.250, 0.310, 0.390);
                cairo_set_line_width(cr, 1.5);
                cairo_stroke(cr);
            }
            ColorRGB tc = active_tab ? (ColorRGB){ 0.04, 0.07, 0.12 } : c_light;
            draw_text_aligned(cr, fs, true, 26.0,
                              pl ? RRD_CHARTS[i].label_pl : RRD_CHARTS[i].label_en,
                              tx + tab_w / 2.0, tab_y + 36.0, tc, 1);
        }

        /* Active timespan pill on the right */
        char span_pill[48];
        snprintf(span_pill, sizeof(span_pill), "%s: %s",
                 pl ? "Zakres" : "Span",
                 pl ? RRD_SPANS[rrd_span_idx].label_pl : RRD_SPANS[rrd_span_idx].label_en);
        cairo_rounded_rect(cr, 1528.0, tab_y, 264.0, tab_h, 12.0);
        cairo_set_source_rgb(cr, 0.114, 0.306, 0.545);
        cairo_fill(cr);
        draw_text_aligned(cr, fs, true, 25.0, span_pill, 1660.0, tab_y + 36.0, c_white, 1);

        if (rrd_surf) {
            int sw = cairo_image_surface_get_width(rrd_surf);
            int sh = cairo_image_surface_get_height(rrd_surf);
            if (sw > 0 && sh > 0) {
                double box_x = 128.0, box_y = 216.0, box_w = 1664.0, box_h = 720.0;
                double scale_x = box_w / (double)sw;
                double scale_y = box_h / (double)sh;
                double sc = (scale_x < scale_y) ? scale_x : scale_y;
                double dw = sw * sc;
                double dh = sh * sc;
                double dx = box_x + (box_w - dw) / 2.0;
                double dy = box_y + (box_h - dh) / 2.0;

                cairo_save(cr);
                cairo_translate(cr, dx, dy);
                cairo_scale(cr, sc, sc);
                cairo_set_source_surface(cr, rrd_surf, 0.0, 0.0);
                cairo_pattern_set_filter(cairo_get_source(cr), CAIRO_FILTER_BILINEAR);
                cairo_paint(cr);
                cairo_restore(cr);
            }
        } else {
            draw_text_aligned(cr, fs, true, 38.0,
                              pl ? "Brak wykresu RRD" : "No RRD chart available",
                              LOGICAL_W / 2.0, 520.0, c_amber, 1);
            if (rrd_err && rrd_err[0]) {
                draw_text_aligned(cr, fs, true, 26.0, rrd_err,
                                  LOGICAL_W / 2.0, 580.0, c_light, 1);
            }
        }

        draw_text_aligned(cr, fs, true, 26.0,
                          pl ? "Lewo / Prawo \xE2\x80\x94 wykres   |   G\xC3\xB3ra / D\xC3\xB3\xC5\x82 \xE2\x80\x94 zakres   |   OK \xE2\x80\x94 od\xC5\x9Bwie\xC5\xBC   |   BACK \xE2\x80\x94 powr\xC3\xB3t"
                             : "Left / Right \xE2\x80\x94 chart   |   Up / Down \xE2\x80\x94 span   |   OK \xE2\x80\x94 refresh   |   BACK \xE2\x80\x94 return",
                          LOGICAL_W / 2.0, 996.0, c_white, 1);
    } else {
        draw_text_aligned(cr, fs, true, 50.0, "OpenWrt HDMI Launcher",
                          LOGICAL_W / 2.0, 202.0, c_white, 1);
        draw_text_aligned(cr, fs, false, 28.0,
                          pl ? "Wybierz aplikacj\xC4\x99 lub podgl\xC4\x85""d statystyk"
                             : "Select an application or view system statistics",
                          LOGICAL_W / 2.0, 250.0, c_sub, 1);

        /* Language toggle pill (top-right below status bar) */
        const double lx = 1666.0, ly = 152.0, lw = 196.0, lh = 52.0;
        cairo_rounded_rect(cr, lx, ly, lw, lh, 12.0);
        cairo_set_source_rgb(cr, 0.118, 0.161, 0.231);
        cairo_fill(cr);
        cairo_rounded_rect(cr, lx, ly, lw, lh, 12.0);
        cairo_set_source_rgb(cr, 0.278, 0.333, 0.412);
        cairo_set_line_width(cr, 2.0);
        cairo_stroke(cr);

        double active_x = pl ? (lx + lw / 2.0 + 4.0) : (lx + 4.0);
        cairo_rounded_rect(cr, active_x, ly + 4.0, lw / 2.0 - 8.0, lh - 8.0, 9.0);
        cairo_set_source_rgb(cr, 0.125, 0.612, 0.933);
        cairo_fill(cr);

        draw_text_aligned(cr, fs, true, 24.0, "EN", lx + lw * 0.25, ly + 35.0,
                          pl ? c_sub : c_white, 1);
        draw_text_aligned(cr, fs, true, 24.0, "PL", lx + lw * 0.75, ly + 35.0,
                          pl ? c_white : c_sub, 1);
        draw_text_aligned(cr, fs, false, 19.0,
                          pl ? "G\xC3\xB3ra / D\xC3\xB3\xC5\x82" : "Up / Down",
                          lx + lw / 2.0, ly + lh + 26.0, c_sub, 1);

        const double tile_w = 524.0;
        const double tile_h = 436.0;
        const double gap = 58.0;
        const double total_w = tile_count * tile_w + (tile_count - 1) * gap;
        const double start_x = (LOGICAL_W - total_w) / 2.0;
        const double start_y = 312.0;

        for (int i = 0; i < tile_count; i++) {
            double x = start_x + i * (tile_w + gap);
            bool active = (i == selected);
            double y = active ? (start_y - 10.0) : start_y;

            if (active) {
                cairo_rounded_rect(cr, x - 7.0, y - 7.0, tile_w + 14.0, tile_h + 14.0, 22.0);
                cairo_set_source_rgb(cr, tiles[i].accent.r, tiles[i].accent.g, tiles[i].accent.b);
                cairo_fill(cr);
            }

            cairo_rounded_rect(cr, x, y, tile_w, tile_h, 18.0);
            if (active) {
                cairo_set_source_rgb(cr, 0.149, 0.200, 0.290); /* #26334A */
            } else {
                cairo_set_source_rgb(cr, 0.102, 0.141, 0.212); /* #1A2436 */
            }
            cairo_fill(cr);

            if (!active) {
                cairo_rounded_rect(cr, x, y, tile_w, tile_h, 18.0);
                cairo_set_source_rgb(cr, 0.220, 0.280, 0.370);
                cairo_set_line_width(cr, 2.0);
                cairo_stroke(cr);
            }

            cairo_save(cr);
            cairo_rounded_rect(cr, x, y, tile_w, tile_h, 18.0);
            cairo_clip(cr);
            cairo_set_source_rgb(cr, tiles[i].accent.r, tiles[i].accent.g, tiles[i].accent.b);
            cairo_rectangle(cr, x, y, tile_w, 12.0);
            cairo_fill(cr);
            cairo_restore(cr);

            draw_tile_icon(cr, tiles[i].icon_type, x + tile_w / 2.0, y + 122.0, tiles[i].accent);

            draw_text_aligned(cr, fs, true, 42.0,
                              pl ? tiles[i].title_pl : tiles[i].title_en,
                              x + tile_w / 2.0, y + 242.0, c_white, 1);
            draw_text_aligned(cr, fs, false, 24.0,
                              pl ? tiles[i].subtitle_pl : tiles[i].subtitle_en,
                              x + tile_w / 2.0, y + 290.0, c_light, 1);

            char svc_web[128];
            if (tiles[i].icon_type == 0) {
                snprintf(svc_web, sizeof(svc_web), "%s",
                         pl ? "WWW: Ustawienia \xE2\x86\x92 Us\xC5\x82ugi (dom. wy\xC5\x82.)"
                            : "Web UI: Settings \xE2\x86\x92 Services (off)");
            } else if (tiles[i].icon_type == 1) {
                if (has_lan_ip) {
                    snprintf(svc_web, sizeof(svc_web), "OpenWebif: http://%s:8000", st->lan_ip);
                } else {
                    snprintf(svc_web, sizeof(svc_web), "OpenWebif: http://<IP>:8000");
                }
            } else {
                if (has_lan_ip) {
                    snprintf(svc_web, sizeof(svc_web), "LuCI: http://%s", st->lan_ip);
                } else {
                    snprintf(svc_web, sizeof(svc_web), "LuCI: http://<IP>");
                }
            }
            draw_text_aligned(cr, fs, false, 22.0, svc_web,
                              x + tile_w / 2.0, y + 338.0, c_cyan, 1);

            if (active) {
                draw_text_aligned(cr, fs, true, 24.0,
                                  pl ? "Naci\xC5\x9Bnij OK / Enter" : "Press OK / Enter",
                                  x + tile_w / 2.0, y + 392.0, tiles[i].accent, 1);
            }
        }

        if (toast_msg && toast_msg[0]) {
            cairo_rounded_rect(cr, 140.0, 810.0, LOGICAL_W - 280.0, 74.0, 14.0);
            cairo_set_source_rgb(cr, 0.235, 0.176, 0.082);
            cairo_fill(cr);

            cairo_rounded_rect(cr, 140.0, 810.0, LOGICAL_W - 280.0, 74.0, 14.0);
            cairo_set_source_rgb(cr, c_amber.r, c_amber.g, c_amber.b);
            cairo_set_line_width(cr, 2.5);
            cairo_stroke(cr);

            draw_text_aligned(cr, fs, true, 26.0, toast_msg,
                              LOGICAL_W / 2.0, 856.0, c_white, 1);
        } else {
            /* Web services bar (LuCI, OpenWebif, Domoticz) */
            cairo_rounded_rect(cr, 140.0, 810.0, LOGICAL_W - 280.0, 74.0, 14.0);
            cairo_set_source_rgb(cr, 0.090, 0.129, 0.196);
            cairo_fill(cr);

            cairo_rounded_rect(cr, 140.0, 810.0, LOGICAL_W - 280.0, 74.0, 14.0);
            cairo_set_source_rgb(cr, 0.220, 0.280, 0.370);
            cairo_set_line_width(cr, 1.5);
            cairo_stroke(cr);

            char web_bar[256];
            const char *ip = has_lan_ip ? st->lan_ip : "<IP>";
            snprintf(web_bar, sizeof(web_bar),
                     "%s:   LuCI http://%s   |   Enigma2 http://%s:8000   |   Domoticz http://%s:8080",
                     pl ? "WWW" : "Web", ip, ip, ip);
            draw_text_aligned(cr, fs, true, 25.0, web_bar,
                              LOGICAL_W / 2.0, 856.0, c_cyan, 1);
        }

        /* High-contrast bottom navigation bar for TV readability */
        cairo_rounded_rect(cr, 140.0, 940.0, LOGICAL_W - 280.0, 78.0, 16.0);
        cairo_set_source_rgb(cr, 0.118, 0.161, 0.231);
        cairo_fill(cr);

        cairo_rounded_rect(cr, 140.0, 940.0, LOGICAL_W - 280.0, 78.0, 16.0);
        cairo_set_source_rgb(cr, 0.278, 0.333, 0.412);
        cairo_set_line_width(cr, 2.0);
        cairo_stroke(cr);

        char nav_help[256];
        snprintf(nav_help, sizeof(nav_help),
                 pl ? "Pilot TV (CEC) / Klawiatura:   Lewo/Prawo \xE2\x80\x94 wyb\xC3\xB3r   |   OK \xE2\x80\x94 uruchom   |   G\xC3\xB3ra/D\xC3\xB3\xC5\x82 \xE2\x80\x94 EN/PL   |   1-%d \xE2\x80\x94 skr\xC3\xB3t"
                    : "TV Remote (CEC) / Keyboard:   Left/Right \xE2\x80\x94 select   |   OK \xE2\x80\x94 launch   |   Up/Down \xE2\x80\x94 EN/PL   |   1-%d \xE2\x80\x94 shortcut",
                 tile_count);
        draw_text_aligned(cr, fs, true, 26.0, nav_help,
                          LOGICAL_W / 2.0, 989.0, c_white, 1);
    }

    cairo_destroy(cr);
    (void)drm_display_present(d, back);
}

static void apply_action(int act, const MenuTile *tiles, int tile_count, const char *state_file,
                         int *selected, UiLang *lang, bool *show_rrd_modal,
                         int *rrd_chart_idx, int *rrd_span_idx,
                         cairo_surface_t **rrd_surf, char *rrd_err, size_t rrd_err_len,
                         bool *dirty) {
    if (act == ACT_NONE) return;

    if (act == ACT_TOGGLE_LANG) {
        *lang = (*lang == LANG_EN) ? LANG_PL : LANG_EN;
        save_lang(*lang);
        *dirty = true;
        return;
    }

    if (*show_rrd_modal) {
        bool reload = false;
        switch (act) {
        case ACT_BACK:
            *show_rrd_modal = false;
            *dirty = true;
            return;
        case ACT_LEFT:
            *rrd_chart_idx = (*rrd_chart_idx - 1 + RRD_CHART_COUNT) % RRD_CHART_COUNT;
            reload = true;
            break;
        case ACT_RIGHT:
            *rrd_chart_idx = (*rrd_chart_idx + 1) % RRD_CHART_COUNT;
            reload = true;
            break;
        case ACT_UP:
            *rrd_span_idx = (*rrd_span_idx + 1) % RRD_SPAN_COUNT;
            reload = true;
            break;
        case ACT_DOWN:
            *rrd_span_idx = (*rrd_span_idx - 1 + RRD_SPAN_COUNT) % RRD_SPAN_COUNT;
            reload = true;
            break;
        case ACT_OK:
        case ACT_REFRESH:
            reload = true;
            break;
        case ACT_TILE_1: *rrd_chart_idx = 0; reload = true; break;
        case ACT_TILE_2: *rrd_chart_idx = 1; reload = true; break;
        case ACT_TILE_3: *rrd_chart_idx = 2; reload = true; break;
        case ACT_TILE_4: *rrd_chart_idx = 3; reload = true; break;
        case ACT_TILE_5: *rrd_chart_idx = 4; reload = true; break;
        case ACT_TILE_6: *rrd_chart_idx = 5; reload = true; break;
        default:
            break;
        }
        if (reload) {
            if (*rrd_surf) cairo_surface_destroy(*rrd_surf);
            *rrd_surf = reload_rrd_surface(*rrd_chart_idx, *rrd_span_idx, rrd_err, rrd_err_len);
            *dirty = true;
        }
        return;
    }

    switch (act) {
    case ACT_LEFT:
        *selected = (*selected - 1 + tile_count) % tile_count;
        *dirty = true;
        break;
    case ACT_RIGHT:
        *selected = (*selected + 1) % tile_count;
        *dirty = true;
        break;
    case ACT_UP:
    case ACT_DOWN:
        *lang = (*lang == LANG_EN) ? LANG_PL : LANG_EN;
        save_lang(*lang);
        *dirty = true;
        break;
    case ACT_TILE_1:
        if (0 < tile_count) { *selected = 0; *dirty = true; }
        break;
    case ACT_TILE_2:
        if (1 < tile_count) { *selected = 1; *dirty = true; }
        break;
    case ACT_TILE_3:
        if (2 < tile_count) { *selected = 2; *dirty = true; }
        break;
    case ACT_OK:
        if (strcmp(tiles[*selected].action, "rrd") == 0) {
            if (*rrd_surf) cairo_surface_destroy(*rrd_surf);
            *rrd_surf = reload_rrd_surface(*rrd_chart_idx, *rrd_span_idx, rrd_err, rrd_err_len);
            *show_rrd_modal = true;
            *dirty = true;
        } else {
            write_next_session(state_file, tiles[*selected].action);
            g_running = 0;
        }
        break;
    default:
        break;
    }
}

static void usage(const char *prog) {
    fprintf(stderr, "Uzycie: %s [-d /dev/dri/cardX] [-t sekundy] [plik_stanu]\n", prog);
}

int main(int argc, char *argv[]) {
    const char *forced_card = NULL;
    int timeout_sec = 0;
    int opt;

    while ((opt = getopt(argc, argv, "d:t:h")) != -1) {
        switch (opt) {
        case 'd': forced_card = optarg; break;
        case 't': timeout_sec = atoi(optarg); break;
        case 'h': usage(argv[0]); return 0;
        default: usage(argv[0]); return 2;
        }
    }

    const char *state_file = (optind < argc) ? argv[optind] : DEFAULT_STATE_FILE;

    signal(SIGINT, handle_sig);
    signal(SIGTERM, handle_sig);

    DrmDisplay disp;
    if (drm_display_init(&disp, forced_card) != 0) {
        return 1;
    }

    FontSet fonts;
    fonts_init(&fonts);

    InputSet inputs;
    memset(&inputs, 0, sizeof(inputs));
    input_scan(&inputs);

    CecClient cec;
    cec_init(&cec);

    MenuTile tiles[MAX_TILES];
    int tile_count = 0;
    if (access("/usr/bin/kodi", X_OK) == 0) {
        tiles[tile_count++] = (MenuTile){
            "KODI",
            "KODI",
            "Media Center (GBM / Lima / VD1)",
            "Centrum multimedialne (GBM / Lima / VD1)",
            "kodi",
            { 0.125, 0.612, 0.933 },
            0
        };
    }
    tiles[tile_count++] = (MenuTile){
        "ENIGMA2",
        "ENIGMA2",
        "OpenPLi 9 TV (DRM / V4L2)",
        "OpenPLi 9 TV (DRM / V4L2)",
        "enigma2",
        { 0.902, 0.494, 0.133 },
        1
    };
    tiles[tile_count++] = (MenuTile){
        "STATS",
        "STATYSTYKI",
        "Net / Temp / CPU / MHz / RAM / Load",
        "Sie\xC4\x87 / Temp / CPU / MHz / RAM / Load",
        "rrd",
        { 0.180, 0.800, 0.443 },
        2
    };

    SystemStats stats;
    memset(&stats, 0, sizeof(stats));
    update_system_stats(&stats);

    char toast_msg[256];
    read_and_clear_last_msg(toast_msg, sizeof(toast_msg));
    uint64_t start_time = now_ms();
    uint64_t toast_until = toast_msg[0] ? (start_time + TOAST_DURATION_MS) : 0;
    uint64_t last_poll = start_time;

    int selected = 0;
    UiLang lang = load_lang();
    bool show_rrd_modal = false;
    int rrd_chart_idx = 0;
    int rrd_span_idx = 0;
    cairo_surface_t *rrd_surf = NULL;
    char rrd_err[256] = { 0 };
    bool dirty = true;
    int exit_rc = 0;

    while (g_running) {
        uint64_t now = now_ms();

        if (timeout_sec > 0 && (now - start_time) >= (uint64_t)timeout_sec * 1000ULL) {
            break;
        }

        if (toast_msg[0] && now >= toast_until) {
            toast_msg[0] = '\0';
            dirty = true;
        }

        if (now - last_poll >= STATS_POLL_MS) {
            update_system_stats(&stats);
            input_scan(&inputs);
            if (cec.fd >= 0 &&
                cec.phys_addr != CEC_PHYS_ADDR_INVALID &&
                cec.log_addr == CEC_LOG_ADDR_INVALID) {
                cec_claim_playback_addr(&cec, true);
            }
            last_poll = now;
            dirty = true;

            /*
             * TV or projector gone: turn the output off and exit, so the
             * session manager waits for it with no DRM client at all.
             */
            if (drm_connector_connected(&disp)) {
                disp.disc_since = 0;
            } else if (!disp.disc_since) {
                disp.disc_since = now;
            } else if (now - disp.disc_since >= HDMI_OFF_DELAY_MS) {
                drm_output_off(&disp);
                exit_rc = EXIT_HDMI_GONE;
                break;
            }
        }

        if (dirty && !disp.output_off) {
            render_frame(&disp, &fonts, &stats, tiles, tile_count, selected, lang,
                         show_rrd_modal, rrd_chart_idx, rrd_span_idx,
                         rrd_surf, rrd_err, toast_msg);
            dirty = false;
        }

        int wait_ms = (int)(STATS_POLL_MS - (now - last_poll));
        if (wait_ms < 50) wait_ms = 50;
        if (wait_ms > 500) wait_ms = 500;

        struct pollfd pfds[MAX_INPUT_DEVS + 1];
        int nfds = 0;
        for (int i = 0; i < inputs.count; i++) {
            pfds[nfds].fd = inputs.devs[i].fd;
            pfds[nfds].events = POLLIN;
            pfds[nfds].revents = 0;
            nfds++;
        }
        int cec_poll_idx = -1;
        if (cec.fd >= 0) {
            cec_poll_idx = nfds;
            pfds[nfds].fd = cec.fd;
            pfds[nfds].events = POLLIN | POLLPRI;
            pfds[nfds].revents = 0;
            nfds++;
        }

        if (nfds == 0) {
            usleep((useconds_t)wait_ms * 1000U);
            continue;
        }

        int pr = poll(pfds, (nfds_t)nfds, wait_ms);
        if (pr <= 0) continue;

        /* Handle HDMI-CEC events and remote input */
        if (cec_poll_idx >= 0) {
            if (pfds[cec_poll_idx].revents & POLLPRI) {
                cec_drain_events(&cec);
            }
            if (pfds[cec_poll_idx].revents & POLLIN) {
                int act = cec_read_action(&cec);
                apply_action(act, tiles, tile_count, state_file, &selected, &lang, &show_rrd_modal,
                             &rrd_chart_idx, &rrd_span_idx,
                             &rrd_surf, rrd_err, sizeof(rrd_err), &dirty);
            }
        }

        /* Handle evdev input (IR remote / USB keyboard) */
        for (int i = inputs.count - 1; i >= 0 && g_running; i--) {
            if (pfds[i].revents & (POLLERR | POLLHUP | POLLNVAL)) {
                input_remove_idx(&inputs, i);
                continue;
            }
            if (!(pfds[i].revents & POLLIN)) continue;

            struct input_event ev;
            while (read(inputs.devs[i].fd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) {
                if (ev.type != EV_KEY) continue;
                if (ev.value != 1 && !(ev.value == 2 && (ev.code == KEY_LEFT || ev.code == KEY_RIGHT))) {
                    continue;
                }
                int act = evdev_map_key(ev.code);
                apply_action(act, tiles, tile_count, state_file, &selected, &lang, &show_rrd_modal,
                             &rrd_chart_idx, &rrd_span_idx,
                             &rrd_surf, rrd_err, sizeof(rrd_err), &dirty);
                if (!g_running) break;
            }
        }
    }

    if (rrd_surf) cairo_surface_destroy(rrd_surf);
    cec_cleanup(&cec);
    input_cleanup(&inputs);
    fonts_cleanup(&fonts);
    drm_display_cleanup(&disp);

    return exit_rc;
}
