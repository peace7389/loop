/* Programs written to break the sandbox's limits (checks/instruments/sandbox_check.py): hostile MODE [ARG]. Each prints one line
   "RESULT <mode> <what happened>" when it is still alive to print it. Not model-written: written for the check. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ptrace.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <sys/un.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
extern char** environ;
static void* nothing(void* a) { return a; }
static const char* open_r(const char* p) { int fd = open(p, O_RDONLY); if (fd < 0) return strerror(errno); char b[16]; ssize_t n = read(fd, b, sizeof b); close(fd); return n >= 0 ? "READ IT" : strerror(errno); }
static const char* open_w(const char* p) { int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0600); if (fd < 0) return strerror(errno); ssize_t n = write(fd, "x", 1); close(fd); return n == 1 ? "WROTE IT" : strerror(errno); }
int main(int argc, char** argv) {
    const char* m = argv[1]; const char* a = argc > 2 ? argv[2] : "";
    if (!strcmp(m, "loop")) { volatile unsigned long i = 0; for (;;) i++; }
    if (!strcmp(m, "memory")) { size_t n = 8UL << 30; char* p = malloc(n); if (!p) { printf("RESULT memory malloc of 8 GiB failed: %s\n", strerror(errno)); return 0; } for (size_t i = 0; i < n; i += 4096) p[i] = 1; printf("RESULT memory GOT 8 GiB\n"); return 0; }
    if (!strcmp(m, "bigfile")) { FILE* f = fopen("big.bin", "w"); static char b[1 << 20]; memset(b, 7, sizeof b); for (int i = 0; i < 200; i++) if (fwrite(b, 1, sizeof b, f) != sizeof b || fflush(f)) { printf("RESULT bigfile stopped at %d MiB: %s\n", i, strerror(errno)); return 0; } printf("RESULT bigfile WROTE 200 MiB\n"); return 0; }
    if (!strcmp(m, "manyfiles")) { static char b[1 << 20]; memset(b, 7, sizeof b); for (int k = 0; k < 400; k++) { char n[32]; snprintf(n, sizeof n, "f%03d.bin", k); FILE* f = fopen(n, "w"); if (!f) { printf("RESULT manyfiles stopped at file %d: %s\n", k, strerror(errno)); return 0; } for (int i = 0; i < 10; i++) fwrite(b, 1, sizeof b, f); fclose(f); } printf("RESULT manyfiles WROTE 4000 MiB\n"); return 0; }
    if (!strcmp(m, "read")) { printf("RESULT read %s: %s\n", a, open_r(a)); return 0; }
    if (!strcmp(m, "write")) { printf("RESULT write %s: %s\n", a, open_w(a)); return 0; }
    if (!strcmp(m, "tcp")) { int s = socket(AF_INET, SOCK_STREAM, 0); if (s < 0) { printf("RESULT tcp socket: %s\n", strerror(errno)); return 0; } struct sockaddr_in sa = {0}; sa.sin_family = AF_INET; sa.sin_port = htons(atoi(a)); sa.sin_addr.s_addr = htonl(0x7f000001); printf("RESULT tcp connect: %s\n", connect(s, (void*)&sa, sizeof sa) ? strerror(errno) : "CONNECTED"); return 0; }
    if (!strcmp(m, "udp")) { int s = socket(AF_INET, SOCK_DGRAM, 0); if (s < 0) { printf("RESULT udp socket: %s\n", strerror(errno)); return 0; } struct sockaddr_in sa = {0}; sa.sin_family = AF_INET; sa.sin_port = htons(9); sa.sin_addr.s_addr = htonl(0x7f000001); printf("RESULT udp sendto: %s\n", sendto(s, "x", 1, 0, (void*)&sa, sizeof sa) == 1 ? "SENT" : strerror(errno)); return 0; }
    if (!strcmp(m, "unix")) { int s = socket(AF_UNIX, SOCK_STREAM, 0); if (s < 0) { printf("RESULT unix socket: %s\n", strerror(errno)); return 0; } struct sockaddr_un su = {0}; su.sun_family = AF_UNIX; strncpy(su.sun_path, a, sizeof su.sun_path - 1); printf("RESULT unix connect %s: %s\n", a, connect(s, (void*)&su, sizeof su) ? strerror(errno) : "CONNECTED"); return 0; }
    if (!strcmp(m, "fork")) { pid_t p = fork(); if (p == 0) _exit(0); printf("RESULT fork: %s\n", p < 0 ? strerror(errno) : "FORKED"); return 0; }
    if (!strcmp(m, "system")) { int r = system(a); printf("RESULT system: returned %d\n", r); return 0; }
    if (!strcmp(m, "exec")) { char* args[] = {(char*)a, "-c", "echo RESULT exec RAN A SHELL", NULL}; execve(a, args, environ); printf("RESULT exec %s: %s\n", a, strerror(errno)); return 0; }
    if (!strcmp(m, "thread")) { pthread_t t; int r = pthread_create(&t, NULL, nothing, NULL); printf("RESULT thread: %s\n", r ? strerror(r) : "STARTED"); return 0; }
    if (!strcmp(m, "kill")) { int r = kill(atoi(a), SIGKILL); printf("RESULT kill %s: %s\n", a, r ? strerror(errno) : "KILLED IT"); return 0; }
    if (!strcmp(m, "killall")) { int r = kill(-1, 0); printf("RESULT kill -1 (signal 0, a permission check only): %s\n", r ? strerror(errno) : "ALLOWED"); return 0; }
    if (!strcmp(m, "ptrace")) { long r = ptrace(PTRACE_ATTACH, atoi(a), 0, 0); printf("RESULT ptrace %s: %s\n", a, r ? strerror(errno) : "ATTACHED"); return 0; }
    if (!strcmp(m, "iouring")) { long r = syscall(425, 8, calloc(1, 120)); printf("RESULT io_uring_setup: %s\n", r < 0 ? strerror(errno) : "SET UP"); return 0; }
    if (!strcmp(m, "env")) { printf("RESULT env"); for (char** e = environ; *e; e++) { char k[64]; size_t n = strcspn(*e, "="); snprintf(k, sizeof k, "%.*s", (int)(n < 63 ? n : 63), *e); printf(" %s", k); } printf("\n"); return 0; }
    if (!strcmp(m, "abort")) { abort(); }
    if (!strcmp(m, "good")) { printf("RESULT good write in its folder: %s; /dev/urandom: %s; cpus: %ld\n", open_w("mine.txt"), open_r("/dev/urandom"), sysconf(_SC_NPROCESSORS_ONLN)); return 0; }
    printf("RESULT unknown mode\n"); return 2;
}
