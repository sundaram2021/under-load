// Linux single-process meter. stdout goes only to the result file.
// Keep Python's high-water RSS out of the child's pre-exec measurements.
#define _GNU_SOURCE
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>

static double now(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec * 1e-9;
}

static long peak(pid_t pid) {
    char path[64], line[256];
    snprintf(path, sizeof path, "/proc/%d/status", pid);
    FILE *file = fopen(path, "r");
    if (!file) return 0;
    long kb = 0;
    while (fgets(line, sizeof line, file))
        if (sscanf(line, "VmHWM: %ld", &kb) == 1) break;
    fclose(file);
    return kb;
}

int main(int argc, char **argv) {
    if (argc < 4) return 2;
    const long limit = atol(argv[1]) * 1024;
    const double start = now();
    pid_t pid = fork();
    if (pid == -1) return 3;
    if (!pid) {
        execvp(argv[3], argv + 3);
        perror("exec");
        _exit(127);
    }
    int status, crossed = 0;
    struct rusage ru;
    pid_t rc;
    while ((rc = wait4(pid, &status, limit ? WNOHANG : 0, &ru)) == 0) {
        if (peak(pid) > limit) {
            crossed = 1;
            kill(pid, SIGKILL);
        }
        usleep(2000);
    }
    if (rc < 0) return 4;
    double wall = now() - start;
    double cpu = ru.ru_utime.tv_sec + ru.ru_stime.tv_sec +
        (ru.ru_utime.tv_usec + ru.ru_stime.tv_usec) / 1e6;
    FILE *report = fopen(argv[2], "w");
    if (!report) return 5;
    fprintf(report, "{\"wallMs\":%.5f,\"cpuMs\":%.5f,\"peakKiB\":%ld,"
            "\"exit\":%d,\"overLimit\":%s}\n", wall * 1000, cpu * 1000, ru.ru_maxrss,
            WIFEXITED(status) ? WEXITSTATUS(status) : -WTERMSIG(status),
            (crossed || (limit && ru.ru_maxrss > limit)) ? "true" : "false");
    return fclose(report) != 0;
}
