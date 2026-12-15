/* Issue #413: minimal SDL_PollEvent key-injection shim for the offscreen GPU client.
 *
 * The #414 virtual-display GPU path uses SDL's offscreen video driver + NVIDIA
 * EGL surfaceless, so there is no X window for xdotool.  Luanti still polls
 * SDL events; this LD_PRELOAD shim watches a runtime control directory for
 * line commands ("tap F12", "down W", "up W") and feeds ordinary SDL key
 * events through the real SDL_PollEvent.  It only affects the process we start
 * and never touches the host display.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>

#include <SDL.h>

typedef int (*poll_fn)(SDL_Event *);

#define MAX_QUEUE 64
#define MAX_PATH_LEN 512

static SDL_Event queue[MAX_QUEUE];
static int queue_head = 0;
static int queue_tail = 0;
static int loaded = 0;
static poll_fn real_poll = NULL;

static void push_event(const SDL_Event *ev)
{
    if (queue_tail - queue_head >= MAX_QUEUE)
        return;
    queue[queue_tail % MAX_QUEUE] = *ev;
    queue_tail++;
}

static int pop_event(SDL_Event *ev)
{
    if (queue_head == queue_tail)
        return 0;
    *ev = queue[queue_head % MAX_QUEUE];
    queue_head++;
    return 1;
}

static int lookup_key(const char *name, SDL_Keycode *sym, SDL_Scancode *scan)
{
    if (strcasecmp(name, "F1") == 0) { *sym = SDLK_F1; *scan = SDL_SCANCODE_F1; return 1; }
    if (strcasecmp(name, "F2") == 0) { *sym = SDLK_F2; *scan = SDL_SCANCODE_F2; return 1; }
    if (strcasecmp(name, "F5") == 0) { *sym = SDLK_F5; *scan = SDL_SCANCODE_F5; return 1; }
    if (strcasecmp(name, "F12") == 0) { *sym = SDLK_F12; *scan = SDL_SCANCODE_F12; return 1; }
    if (strcasecmp(name, "W") == 0) { *sym = SDLK_w; *scan = SDL_SCANCODE_W; return 1; }
    if (strcasecmp(name, "A") == 0) { *sym = SDLK_a; *scan = SDL_SCANCODE_A; return 1; }
    if (strcasecmp(name, "S") == 0) { *sym = SDLK_s; *scan = SDL_SCANCODE_S; return 1; }
    if (strcasecmp(name, "D") == 0) { *sym = SDLK_d; *scan = SDL_SCANCODE_D; return 1; }
    if (strcasecmp(name, "ESC") == 0) { *sym = SDLK_ESCAPE; *scan = SDL_SCANCODE_ESCAPE; return 1; }
    return 0;
}

static void make_key(SDL_Event *ev, SDL_Keycode sym, SDL_Scancode scan, int down)
{
    memset(ev, 0, sizeof(*ev));
    ev->type = down ? SDL_KEYDOWN : SDL_KEYUP;
    ev->key.type = down ? SDL_KEYDOWN : SDL_KEYUP;
    ev->key.timestamp = 0;
    ev->key.windowID = 0;
    ev->key.state = down ? SDL_PRESSED : SDL_RELEASED;
    ev->key.repeat = 0;
    ev->key.keysym.sym = sym;
    ev->key.keysym.scancode = scan;
    ev->key.keysym.mod = KMOD_NONE;
}

static void process_command_file(void)
{
    const char *dir = getenv("VD_KEYINJECT_DIR");
    if (!dir || !dir[0])
        return;
    char path[MAX_PATH_LEN];
    char tmp_path[MAX_PATH_LEN];
    char ack_path[MAX_PATH_LEN];
    snprintf(path, sizeof(path), "%s/request", dir);
    snprintf(tmp_path, sizeof(tmp_path), "%s/request.processing", dir);
    snprintf(ack_path, sizeof(ack_path), "%s/ack", dir);
    if (rename(path, tmp_path) != 0)
        return;
    FILE *handle = fopen(tmp_path, "r");
    if (handle) {
        char line[128];
        while (fgets(line, sizeof(line), handle)) {
            char verb[16];
            char keyname[16];
            if (sscanf(line, "%15s %15s", verb, keyname) != 2)
                continue;
            SDL_Keycode sym;
            SDL_Scancode scan;
            if (!lookup_key(keyname, &sym, &scan))
                continue;
            SDL_Event ev;
            if (strcasecmp(verb, "tap") == 0) {
                make_key(&ev, sym, scan, 1);
                push_event(&ev);
                make_key(&ev, sym, scan, 0);
                push_event(&ev);
            } else if (strcasecmp(verb, "down") == 0) {
                make_key(&ev, sym, scan, 1);
                push_event(&ev);
            } else if (strcasecmp(verb, "up") == 0) {
                make_key(&ev, sym, scan, 0);
                push_event(&ev);
            }
        }
        fclose(handle);
    }
    unlink(tmp_path);
    FILE *ack = fopen(ack_path, "w");
    if (ack) {
        fprintf(ack, "ok\n");
        fclose(ack);
    }
}

int SDL_PollEvent(SDL_Event *event)
{
    if (!loaded) {
        real_poll = (poll_fn)dlsym(RTLD_NEXT, "SDL_PollEvent");
        loaded = 1;
    }
    if (real_poll && real_poll(event) > 0)
        return 1;
    if (pop_event(event))
        return 1;
    process_command_file();
    if (pop_event(event))
        return 1;
    return 0;
}
