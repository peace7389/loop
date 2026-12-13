"""The limits model-written code runs under (2026-12-13, plans/2026-12-13-instruments-design.md section 6): a launcher put in front of an
instrument's build and of every listening run, and run(), which starts it and watches it. What is enforced without the administrator:
  time      a limit on the wall clock (run() kills the whole process group) and the same on CPU time (RLIMIT_CPU)
  memory    RLIMIT_AS per process
  output    RLIMIT_FSIZE per file, RLIMIT_NOFILE, no core files; run() kills it when its folder passes a size in all
  files     Landlock (ABI 4): write only in its own folder; read only the paths given; run only the programs given
  network   Landlock: no TCP connect or bind; seccomp: no socket at all (TCP, UDP, unix: no tmux, no server on this machine)
  others    seccomp: no signal to another process, no ptrace or another process's memory, no io_uring, bpf, perf_event_open,
            userfaultfd, keyctl, namespaces; profile "run": no new process or thread either (a simulation is one thread)
  env       empty but PATH, LD_LIBRARY_PATH, HOME and TMPDIR (its folder), LANG=C; nice 10
The launcher: python3 -I sandbox.py PROFILE DIR TIME_S MEM_B FSIZE_B NOFILE --read P ... --exec F ... -- PROGRAM ARGS..."""
import ctypes, os, signal, subprocess, sys, time
from pathlib import Path

# ---------------------------------------------------------------- Landlock (x86_64 syscalls, ABI 1 to 4)
SYS_CREATE, SYS_ADD, SYS_RESTRICT = 444, 445, 446
FS_EXECUTE, FS_WRITE_FILE, FS_READ_FILE, FS_READ_DIR = 1 << 0, 1 << 1, 1 << 2, 1 << 3
FS_ALL = (1 << 15) - 1                      # every right of ABI 1 to 4 (execute .. truncate)
NET_ALL = (1 << 2) - 1                      # bind and connect TCP (ABI 4)
READ = FS_READ_FILE | FS_READ_DIR
FILE_RIGHTS = FS_EXECUTE | FS_WRITE_FILE | FS_READ_FILE | (1 << 14)   # the rights a rule on a file (not a folder) may hold
PR_SET_NO_NEW_PRIVS = 38


class RulesetAttr(ctypes.Structure):
    _fields_ = [("handled_access_fs", ctypes.c_uint64), ("handled_access_net", ctypes.c_uint64)]


class PathBeneath(ctypes.Structure):
    _pack_ = 1
    _layout_ = "ms"   # the same bytes as the kernel's packed struct (12); said so that Python does not warn
    _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]


def landlock(rules):
    """rules: (path, rights). Everything else on the file system is refused, and so is every TCP bind and connect."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    if libc.syscall(SYS_CREATE, None, ctypes.c_size_t(0), ctypes.c_uint32(1)) < 4:
        raise SystemExit("sandbox: Landlock ABI 4 is needed (file system and TCP)")
    attr = RulesetAttr(FS_ALL, NET_ALL)
    fd = libc.syscall(SYS_CREATE, ctypes.byref(attr), ctypes.c_size_t(ctypes.sizeof(attr)), ctypes.c_uint32(0))
    if fd < 0:
        raise SystemExit(f"sandbox: landlock_create_ruleset: {os.strerror(ctypes.get_errno())}")
    for path, rights in rules:
        p = os.open(path, os.O_PATH | os.O_CLOEXEC)
        if not os.path.isdir(path):
            rights &= FILE_RIGHTS
        pb = PathBeneath(rights, p)
        if libc.syscall(SYS_ADD, ctypes.c_int(fd), ctypes.c_int(1), ctypes.byref(pb), ctypes.c_uint32(0)) < 0:
            raise SystemExit(f"sandbox: landlock_add_rule {path}: {os.strerror(ctypes.get_errno())}")
        os.close(p)
    if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
        raise SystemExit("sandbox: no_new_privs failed")
    if libc.syscall(SYS_RESTRICT, ctypes.c_int(fd), ctypes.c_uint32(0)) < 0:
        raise SystemExit(f"sandbox: landlock_restrict_self: {os.strerror(ctypes.get_errno())}")
    os.close(fd)


# ---------------------------------------------------------------- seccomp (libseccomp)
ALLOW, EPERM = 0x7FFF0000, 0x00050000 | 1
CMP_NE = 1


class ArgCmp(ctypes.Structure):
    _fields_ = [("arg", ctypes.c_uint), ("op", ctypes.c_int), ("a", ctypes.c_uint64), ("b", ctypes.c_uint64)]


DENY = ("socket", "socketpair", "ptrace", "process_vm_readv", "process_vm_writev", "io_uring_setup", "io_uring_enter", "io_uring_register",
        "bpf", "perf_event_open", "userfaultfd", "keyctl", "add_key", "request_key", "pidfd_send_signal", "pidfd_open", "pidfd_getfd",
        "kcmp", "rt_sigqueueinfo", "rt_tgsigqueueinfo", "tkill", "unshare", "setns", "personality", "mount", "umount2", "chroot",
        "pivot_root", "swapon", "swapoff", "reboot", "kexec_load", "kexec_file_load", "init_module", "finit_module", "delete_module",
        "acct", "quotactl", "ioperm", "iopl", "name_to_handle_at", "open_by_handle_at", "lookup_dcookie", "fanotify_init", "move_mount",
        "open_tree", "fsopen", "fsmount", "fsconfig", "fspick", "mbind", "migrate_pages", "move_pages", "set_mempolicy", "vmsplice")
NO_PROCESS = ("clone", "clone3", "fork", "vfork")


def seccomp(profile):
    lib = ctypes.CDLL("libseccomp.so.2", use_errno=True)
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add_array.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint, ctypes.POINTER(ArgCmp)]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(ALLOW)
    if not ctx:
        raise SystemExit("sandbox: seccomp_init failed")
    me = os.getpid()   # the program keeps this process's id across exec

    def rule(name, cmps=()):
        nr = lib.seccomp_syscall_resolve_name(name.encode())
        if nr < 0:
            return
        arr = (ArgCmp * max(1, len(cmps)))(*cmps) if cmps else None
        if lib.seccomp_rule_add_array(ctypes.c_void_p(ctx), EPERM, nr, len(cmps), arr) != 0:
            raise SystemExit(f"sandbox: seccomp rule {name} failed")
    for name in DENY + (NO_PROCESS if profile == "run" else ()):
        rule(name)
    rule("kill", [ArgCmp(0, CMP_NE, me, 0)])       # a signal only to itself (abort() sends one)
    rule("tgkill", [ArgCmp(0, CMP_NE, me, 0)])
    if lib.seccomp_load(ctypes.c_void_p(ctx)) != 0:
        raise SystemExit("sandbox: seccomp_load failed")


# ---------------------------------------------------------------- the launcher
def launch(argv):
    profile, folder, time_s, mem_b, fsize_b, nofile = argv[:6]
    rest = argv[6:]
    reads, execs, cmd = [], [], []
    mode = None
    for i, a in enumerate(rest):
        if a == "--":
            cmd = rest[i + 1:]
            break
        if a in ("--read", "--exec"):
            mode = a
        elif mode == "--read":
            reads.append(a)
        elif mode == "--exec":
            execs.append(a)
    if profile not in ("run", "build") or not cmd:
        raise SystemExit("sandbox: PROFILE (run or build) DIR TIME_S MEM_B FSIZE_B NOFILE --read .. --exec .. -- PROGRAM ..")
    import resource
    t = int(float(time_s))
    resource.setrlimit(resource.RLIMIT_CPU, (t, t + 5))
    resource.setrlimit(resource.RLIMIT_AS, (int(mem_b), int(mem_b)))
    resource.setrlimit(resource.RLIMIT_FSIZE, (int(fsize_b), int(fsize_b)))
    resource.setrlimit(resource.RLIMIT_NOFILE, (int(nofile), int(nofile)))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.nice(10)
    folder = os.path.realpath(folder)
    rules = [(folder, FS_ALL & ~FS_EXECUTE)]
    rules += [(os.path.realpath(p), READ) for p in reads if os.path.exists(p)]
    rules += [(os.path.realpath(p), FS_EXECUTE | READ) for p in execs if os.path.exists(p)]
    rules += [("/dev/null", FS_READ_FILE | FS_WRITE_FILE), ("/dev/urandom", FS_READ_FILE), (f"/proc/{os.getpid()}", READ),
              ("/sys/devices/system/cpu", READ), ("/etc/ld.so.cache", FS_READ_FILE)]
    landlock(rules)
    seccomp(profile)
    env = {"PATH": "/usr/bin:/bin", "HOME": folder, "TMPDIR": folder, "LANG": "C", "LC_ALL": "C",
           **({"LD_LIBRARY_PATH": os.environ["SANDBOX_LD_LIBRARY_PATH"]} if os.environ.get("SANDBOX_LD_LIBRARY_PATH") else {})}
    os.chdir(folder)
    for sig in (signal.SIGXFSZ, signal.SIGPIPE):   # Python ignores both, and a program inherits that: past the file size limit it is killed
        signal.signal(sig, signal.SIG_DFL)
    os.execve(cmd[0], cmd, env)


# ---------------------------------------------------------------- the harness's side
SYSTEM_READ = ["/usr/lib/x86_64-linux-gnu", "/lib/x86_64-linux-gnu", "/usr/lib64", "/lib64"]
LOADER = "/lib64/ld-linux-x86-64.so.2"


def folder_bytes(d):
    n = 0
    for root, _, files in os.walk(d):
        for f in files:
            try:
                n += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return n


def run(profile, folder, cmd, time_s, mem_b=4 << 30, fsize_b=64 << 20, nofile=64, folder_cap=256 << 20, reads=(), execs=(), ld_path=None,
        stdout=None, stderr=None):
    """Run cmd under the limits; returns (exit code, what stopped it: None, "time", "output"). The process group is killed at a limit."""
    env = {"SANDBOX_LD_LIBRARY_PATH": ld_path} if ld_path else {}
    argv = [sys.executable, "-I", str(Path(__file__).resolve()), profile, str(folder), str(time_s), str(mem_b), str(fsize_b), str(nofile),
            "--read", *SYSTEM_READ, *reads, "--exec", LOADER, *execs, "--", *cmd]
    p = subprocess.Popen(argv, cwd=folder, env={"PATH": "/usr/bin:/bin", **env}, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=stdout or subprocess.DEVNULL, stderr=stderr or subprocess.DEVNULL)
    t0, why = time.time(), None
    while p.poll() is None:
        time.sleep(0.1)
        if time.time() - t0 > time_s:
            why = "time"
        elif folder_bytes(folder) > folder_cap:
            why = "output"
        if why:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait()
            break
    return p.returncode, why


if __name__ == "__main__":
    launch(sys.argv[1:])
