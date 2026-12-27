/* Loads inspector.py inside a running GTK 3 or GTK 4 program, whatever language it is written in.
   Build: gcc -shared -fPIC -o preload.so preload.c -ldl -lpthread     Use: LD_PRELOAD=preload.so app */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#define SCRIPT "exec(compile(open('/tmp/harness/inspector/inspector.py').read(), 'inspector.py', 'exec'), {'__name__': 'inspector'})"

static void *symbol(const char *name)
{
    static void *python;
    void *found = dlsym(RTLD_DEFAULT, name);
    if (found)
        return found;
    if (!python)
        python = dlopen("libpython3.14.so.1.0", RTLD_NOW | RTLD_GLOBAL);
    if (!python)
        python = dlopen("libpython3.so", RTLD_NOW | RTLD_GLOBAL);
    return python ? dlsym(python, name) : NULL;
}

static int start(void *unused)
{
    int (*ready)(void) = symbol("Py_IsInitialized"), (*lock)(void) = symbol("PyGILState_Ensure");
    void (*begin)(int) = symbol("Py_InitializeEx"), *(*release)(void) = symbol("PyEval_SaveThread"), (*unlock)(int) = symbol("PyGILState_Release");
    int (*run)(const char *, void *) = symbol("PyRun_SimpleStringFlags");
    if (!ready || !run) {
        fprintf(stderr, "inspector: libpython not found\n");
        return 0;
    }
    int ours = !ready(), held = 0;
    if (ours)
        begin(0);
    else
        held = lock();
    run(SCRIPT, NULL);
    if (ours)
        release();
    else
        unlock(held);
    return 0;
}

static void *wait_for_gtk(void *unused)
{
    for (int i = 0; i < 400; i++) {
        usleep(50000);
        if (!dlopen("libgtk-4.so.1", RTLD_NOW | RTLD_NOLOAD) && !dlopen("libgtk-3.so.0", RTLD_NOW | RTLD_NOLOAD))
            continue;
        void *glib = dlopen("libglib-2.0.so.0", RTLD_NOW | RTLD_NOLOAD);
        unsigned (*idle)(int, int (*)(void *), void *, void *) = glib ? dlsym(glib, "g_idle_add_full") : NULL;
        usleep(300000);
        if (idle)
            idle(300, start, NULL, NULL);
        return NULL;
    }
    return NULL;
}

__attribute__((constructor)) static void load(void)
{
    pthread_t thread;
    if (getenv("GSB_INSPECT") && !pthread_create(&thread, NULL, wait_for_gtk, NULL))
        pthread_detach(thread);
}
